"""Measure the V2 state limits through the chip's pins.

    python3 -m sim.fastpins && python3 -m docs.v2-evidence.state_limits
    python3 -m sim.fastpins build/routed.v && python3 -m docs.v2-evidence.state_limits build/routed.v

Random minimal one-bit machines are loaded at each limit and one past it.
"""
import random, sys
from sim.fastpins import Chip
from sim.test_slice5_ltimed import load
from sim.test_slice6_deep_xray import Setup
from compiler.ltimed_xray import access
from compiler.lstar_learner import Learner
from compiler.runtime import configure, hot_word, packet, write_word
from compiler.slice6 import csr

NET = sys.argv[1] if len(sys.argv) > 1 else None
CLONE = 2  # lane 1 as a lane mask


def machine(n):
    """n reachable, pairwise distinguishable states."""
    r = random.Random(n)
    m = [tuple((2*q+1+b if 2*q+1+b < n else r.randrange(n), r.randrange(2)) for b in (0, 1)) for q in range(n)]
    part = [a[1]*2+b[1] for a, b in m]
    while True:
        rows = [(part[q], part[a[0]], part[b[0]]) for q, (a, b) in enumerate(m)]
        ids = {row: i for i, row in enumerate(dict.fromkeys(rows))}
        if len(ids) == len(set(part)):
            break
        part = [ids[row] for row in rows]
    assert len(ids) == n
    return tuple(m)


class Peer:
    name = "limit"

    def __init__(self, m):
        self.m = m
        self.reset()

    def beacon(self):
        return [(2*(i & 1), 16) for i in range(32)]

    def reset(self):
        self.q = 0

    def step(self, bit, _):
        self.q, y = self.m[self.q][bit]
        return y


def three_word_image(m, settle=6):
    """Signal Lab's clone: a wait word, then a pair indexed by the sampled bit."""
    base = 2*((len(m)+1)//2)
    words = {}
    for q, row in enumerate(m):
        words[q] = (base+2*q) << 23 | 1 << 21 | settle << 6 | 1
        for bit, (nxt, y) in enumerate(row):
            words[base+2*q+bit] = nxt << 23 | (1+y) << 17 | 4
    return words


def alone(n):
    m = machine(n)
    words = three_word_image(m)
    if len(words) > 512:
        return f"alone {n}: needs {len(words)} words, does not fit"
    chip = Chip(NET)
    s = Setup(chip, Peer(m))
    boot = packet(0)+load(CLONE, {}, False)+configure(CLONE, mask=4, idle=0)+csr(1, 40, 1)+csr(1, 33, 0)
    for i, x in enumerate((1, 0, 0, 0, 0, 0, 0, 0)):
        boot += csr(1, 52+i, x)
    for a, w in words.items():
        boot += write_word(CLONE, a, w)
    chip.send(boot)
    seen = set()
    for prefix in access(m).values():
        for bit in "01":
            word = prefix+bit
            s.launch(word)
            out = chip.run([(0, int(x), k) for x in word for k in (s.t-1, 1)])[1::2]
            q = 0
            for x, v in zip(word, out):
                seen.add((q, x))
                q, y = m[q][int(x)]
                assert v & 4 and v >> 10 & 1 == y
    chip.close()
    assert len(seen) == 2*n
    return f"alone {n}: {len(words)} words, {len(seen)} of {2*n} transitions reply correctly"


def shadow(n):
    m = machine(n)
    chip = Chip(NET)
    s = Setup(chip, Peer(m))
    try:
        s.program(m, True)
    except ValueError as e:
        chip.close()
        return f"shadow {n}: {e}"
    words = [(q, p+b) for q, p in access(m).items() for b in "01"]
    for _, word in words:
        assert s.trial(word) is None
    assert s.coverage() == 2**n-1
    for q, word in words:
        fault = s.trial(word, fault=True)
        assert fault.prefix(m) == word and fault.witness >> 11 & 31 == q
    chip.close()
    return f"shadow {n}: 0 false alarms, {len(words)} of {len(words)} faults caught with the right state in the witness"


def learn(n):
    m = machine(n)
    chip = Chip(NET)
    s = Setup(chip, Peer(m))
    r = random.Random(3)
    guesses = []

    def check(guess):
        guesses.append(len(guess))
        s.program(guess, True)
        for prefix in access(guess).values():
            for _ in range(8):
                if fault := s.trial(prefix+"".join(r.choice("01") for _ in range(12))):
                    return fault

    found = Learner(s.mq, check).learn()
    chip.close()
    todo = [(0, 0)]
    for a, b in todo:
        for x in (0, 1):
            assert found[a][x][1] == m[b][x][1]
            pair = found[a][x][0], m[b][x][0]
            if pair not in todo:
                todo.append(pair)
    return f"learned {n}: guesses {guesses}, final machine equals the device"


for test, n in ((shadow, 32), (shadow, 33), (learn, 32), (alone, 170), (alone, 171)):
    print(test(n), flush=True)
