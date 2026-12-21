"""Exhaust reachable reference/HDL pairs at synchronous symbol boundaries."""
from collections import deque
from pathlib import Path
from copy import copy
import re
from sim.threshold_switch import Switch

HDL = Path("docs/judge/recovered_switch.v")


def extract(source):
    # Accept only the generator's synchronous case grammar, including reset.
    source = re.sub(r"//[^\n]*|\s+", "", source)
    head = ("modulerecovered_switch(inputwireclk,rst_n,symbol,outputregreply);"
            "reg[3:0]state;always@(posedgeclk)beginif(!rst_n)beginstate<=0;"
            "reply<=0;endelsecase({state,symbol})")
    tail = "default:beginstate<=0;reply<=0;endendcaseendendmodule"
    assert source.startswith(head) and source.endswith(tail)
    body = source[len(head):-len(tail)]
    rules = {}
    while body:
        match = re.match(r"5'd(\d+):beginstate<=4'd(\d+);reply<=1'b([01]);end", body)
        assert match, body[:80]
        key, dest, reply = map(int, match.groups())
        assert key not in rules and dest < 14
        rules[key] = dest, reply
        body = body[match.end():]
    assert set(rules) == set(range(28))
    return rules


def check(path=HDL):
    ref = Switch()
    ref.reset()
    rules = extract(path.read_text())
    pending = deque([(ref, 0, "")])
    seen, used = set(), set()
    while pending:
        peer, state, prefix = pending.popleft()
        key = peer._phase, peer._gain, state
        if key in seen:
            continue
        seen.add(key)
        for bit in (0, 1):
            nxt = copy(peer)
            _, expected = nxt.transfer(bit)
            index = 2*state + bit
            dest, reply = rules[index]
            assert expected == reply, (prefix + str(bit), key, expected, reply)
            used.add(index)
            pending.append((nxt, dest, prefix + str(bit)))
    assert len(seen) == 16 and used == set(rules)
    print("Synchronous symbol-level equivalence from reset: 16 pairs, 32 edges, 28 HDL rules, 0 mismatches")


if __name__ == "__main__":
    check()
