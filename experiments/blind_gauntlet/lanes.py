"""Rule graphs to V2 SRAM words, on the repository's own word packer and CSR encoder.

A node waits for one kind of event. Its rules say what happens then: pin command,
datapath operation, time to the next event and the next node. Lanes that share a
graph and get the same start byte stay in lockstep and differ only in pin commands.
"""
from types import SimpleNamespace
from compiler.protocols.lanes import Rules
from compiler.runtime import compact_config, configure, link, packet, write_word
from model.transducer_sim import pack_compact

TIMER, EDGE, AUX = 1, 2, 4
TICK, RISE, FALL, READY, LAST = 1, 2, 3, 4, 5
HOLD, LOW, HIGH, TX, FREE, TOGGLE, DRAIN = 0, 1, 2, 3, 4, 5, 7
IN, OUT, PUSH, POP, COUNT = 1, 2, 3, 4, 5
LONGEST = 2047
BLANK = 1 << 26 | 1 << 20  # sets the lane error flag in either encoding, then stops


class Node:
    def __init__(self, wait):
        self.wait, self.rules = wait, {}


class Graph:
    def __init__(self):
        self.nodes = []

    def node(self, wait=TIMER):
        self.nodes.append(Node(wait))
        return self.nodes[-1]

    def on(self, src, to=None, pin=HOLD, op=0, wait=0, ticks=1, bit=None, event=None, error=False):
        """Rule from src. wait is in clocks for a timer node, ticks counts pad edges."""
        to = to or self.node(TIMER if wait else EDGE)
        assert (bit, event) not in src.rules and bool(wait) == (to.wait == TIMER)
        steps = pieces(wait, LONGEST) if wait else [0]*(ticks if to.wait == EDGE else 1)
        for i, d in enumerate(steps):
            last = i == len(steps) - 1
            nxt = to if last else self.node(to.wait)
            src.rules[(bit, event)] = SimpleNamespace(to=nxt, pin=pin, op=op, reload=d, error=error)
            src, pin, op, bit, event, error = nxt, HOLD, 0, None, None, False
        return to

    def place(self):
        """Wide fan-out first. Unreachable words inside a block are free for other nodes."""
        used, base = set(), {}
        for n in sorted(self.nodes, key=lambda n: -len(offsets(n))):
            stride, size = span(n)
            spots = [o for o, _ in offsets(n)]
            assert spots, 'node without rules'
            for b in range(0, 512, size):
                if not used.intersection(b + o for o in spots):
                    break
            else:
                raise ValueError('program needs more than 512 words')
            used.update(b + o for o in spots)
            base[id(n)] = b, stride
        return base

    def words(self, lane):
        base, out = self.place(), {}
        for n in self.nodes:
            for o, r in offsets(n):
                pin = r.pin.get(lane, HOLD) if isinstance(r.pin, dict) else r.pin
                out[base[id(n)][0] + o] = pack_compact(*base[id(r.to)], pin=pin, reload=r.reload, op=r.op,
                                                       mask=r.to.wait, error=r.error)
        return out


def span(n):
    keys = n.rules
    if any(e in (TICK, LAST) for _, e in keys):
        return 3, 16
    if any(e in (RISE, FALL) for _, e in keys):
        return 2, 4
    return (1, 2) if any(b is not None for b, _ in keys) else (0, 1)


def offsets(n):
    stride, _ = span(n)
    out = []
    for (bit, event), r in n.rules.items():
        for b in (0, 1) if bit is None else (bit,):
            if stride == 3:
                out.append((8*b + event, r))
            elif stride == 2:
                out += [(2*(e & 1) + b, r) for e in ((RISE, FALL) if event is None else (event,))]
            elif stride == 1:
                out.append((b, r))
        if stride == 0:
            out.append((0, r))
    assert len({o for o, _ in out}) == len(out)
    return out


def pieces(total, most):
    n = -(-total//most)
    out = [total//n + (i < total % n) for i in range(n)]
    assert min(out) >= 3, total
    return out


def compact(graph, lane, first, *, clock=6, sample=6, **config):
    """Load one lane. clock and sample are UIO numbers, 6 is constant zero."""
    words = graph.words(lane)
    blocks = SimpleNamespace(blocks={'first': graph.place()[id(first)]}, entries=words)
    config = dict(dict(mask=first.wait), **config)
    return (blank(lane, {}) + configure(1 << lane, **config) + link(1 << lane) +
            compact_config(lane, blocks, initial='first', restart='first', clock=clock, sample=sample,
                           trigger=6, stream=False)), len(words)


def ticker(lane, pattern):
    """Free-running lane that toggles its pad after each interval in pattern (clocks)."""
    parts = []  # (toggle on entry, clocks, uses the 31-pass counter loop)
    for d in pattern:
        n = 1 if d <= 4095 else -(-d//131040)
        parts += [(i == 0, d//n + (i < d % n), d > 4095) for i in range(n)]
    t = Rules()
    for i in range(len(parts)):
        toggle, d, loop = parts[(i + 1) % len(parts)]
        t.add(i, LAST, (i + 1) % len(parts), TOGGLE if toggle else HOLD, d - 31*(d//32) if loop else d,
              COUNT if loop else 0)
        if parts[i][2]:
            t.add(i, TICK, i, delay=parts[i][1]//32, op=IN)
    return (configure(1 << lane, state=len(parts) - 1, mask=TIMER, bits=31, idle=0) + link(1 << lane) +
            blank(lane, t)), len(t)


def metronome(lane, first, then):
    """Free-running lane that toggles its pad at GO, first clocks later, and every then clocks after that."""
    t = Rules()
    t.add(0, LAST, 1, TOGGLE, first)
    t.add(1, LAST, 1, TOGGLE, then)
    return configure(1 << lane, state=0, mask=TIMER, idle=0) + link(1 << lane) + blank(lane, t), len(t)


def blank(lane, words):
    """Every word the program does not use raises the lane error flag, so a stray lookup is visible."""
    return [x for k in range(512) for x in write_word(1 << lane, k, words.get(k, BLANK))]
