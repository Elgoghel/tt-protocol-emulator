#!/usr/bin/env python3
"""Compare a learned machine with the mystery protocol, written again from its
description and not from the firmware's table. Exact, over all input words.

    python3 truth.py RUN/report.json
"""
import json
import sys


def reset():
    return dict(tail="", open=False, reg=0, op="", left=0, data=0)


def step(s, x):
    """Unlock on 10110, then opcodes 00 nop, 01 read, 10 write, 11 lock."""
    s = dict(s)
    if not s["open"]:
        s["tail"] = (s["tail"] + x)[-5:]
        if s["tail"] == "10110":
            return dict(reset(), open=True), 1
        return s, 0
    if len(s["op"]) < 2:
        s["op"] += x
        if len(s["op"]) == 1:
            return s, 0
        if s["op"] == "11":
            return reset(), 0
        if s["op"] == "00":
            s["op"] = ""
            return s, 0
        s["left"], s["data"] = 2, 0
        return s, 1
    s["left"] -= 1
    last = s["left"] == 0
    if s["op"] == "01":
        out = s["reg"] >> s["left"] & 1
    else:
        s["data"] = s["data"] << 1 | int(x)
        out = (s["reg"] >> 1 ^ s["reg"]) & 1 if last else 0
        if last:
            s["reg"] = s["data"]
    if last:
        s["op"], s["data"] = "", 0
    return s, out


def key(s):
    return tuple(s.values())


def compare(m):
    todo, seen = [(0, reset(), "")], set()
    while todo:
        q, s, word = todo.pop()
        if (q, key(s)) in seen:
            continue
        seen.add((q, key(s)))
        for x in "01":
            nxt, y = m[q][int(x)]
            ref, want = step(s, x)
            assert y == want, f"differs on {word + x}"
            todo.append((nxt, ref, word + x))
    return seen


def minimal(m):
    part = [tuple(y for _, y in row) for row in m]
    while True:
        new = [(part[q], *(part[n] for n, _ in m[q])) for q in range(len(m))]
        if len(set(new)) == len(set(part)):
            return len(set(part))
        ids = {v: i for i, v in enumerate(dict.fromkeys(new))}
        part = [ids[v] for v in new]


if __name__ == "__main__":
    m = json.load(open(sys.argv[1]))["mystery"]["machine"]
    pairs = compare(m)
    assert {q for q, _ in pairs} == set(range(len(m))) and minimal(m) == len(m)
    bad = [[list(e) for e in row] for row in m]
    bad[len(m) // 2][1][1] ^= 1
    try:
        compare(bad)
    except AssertionError:
        print(f"truth: PASS, {len(m)} states, equal to the protocol on every input, minimal, one flipped reply is caught")
    else:
        raise SystemExit("the check itself is broken: it accepted a corrupted table")
