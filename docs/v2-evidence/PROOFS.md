# V2 formal and equivalence evidence

[README](../../README.md) · [Signoff](SIGNOFF.md) · [Protocol tests](TESTS.md) · [Claim ledger](CLAIMS.md)

Run on 26 December 2026 from a clean clone of `60198ea` with OSS CAD Suite 2026-12-13 on Linux. The blocks are the tools' own output.

## Property proofs

Each task is checked by SymbiYosys with the Bitwuzla solver. "Proved" means unbounded k-induction, not a bounded search. The cover runs confirm that interesting states are reachable, so the proofs are not vacuous.

| Task | What it covers | Assertions | Cover points |
|---|---|---|---|
| [`compact.sby`](../../formal/compact.sby) | Compact-rule lane: address formation, response alignment, abort priority, pin commands, shadow output disabled, witness frozen | Proved | 3 reached |
| [`lane_formal.sby`](../../formal/lane_formal.sby) | Legacy-rule lane: retirement, queues, timer, witness | Proved | 9 reached |
| [`live_formal.sby`](../../formal/live_formal.sby) | Optional serializer: FIFO, CRC update, faults | Proved | 3 reached |
| [`codec_formal.sby`](../../formal/codec_formal.sby) | Line codec | Proved | 3 reached |
| [`period_formal.sby`](../../formal/period_formal.sby) | Period estimator | Proved | 3 reached |
| [`top_formal.sby`](../../formal/top_formal.sby) | Host interface, SRAM write gating, shadow release, launch cancel on mismatch, recorder | Proved | 10 reached |

```text
SBY 10:43:35 [compact_prove] summary: successful proof by k-induction.
SBY 10:43:35 [compact_prove] DONE (PASS, rc=0)
SBY 10:43:35 [compact_cover] DONE (PASS, rc=0)
SBY 10:43:37 [lane_formal_prove] summary: successful proof by k-induction.
SBY 10:43:37 [lane_formal_prove] DONE (PASS, rc=0)
SBY 10:43:43 [lane_formal_cover] DONE (PASS, rc=0)
SBY 10:43:43 [live_formal_prove] summary: successful proof by k-induction.
SBY 10:43:43 [live_formal_prove] DONE (PASS, rc=0)
SBY 10:43:43 [live_formal_cover] DONE (PASS, rc=0)
SBY 10:43:44 [codec_formal_prove] summary: successful proof by k-induction.
SBY 10:43:44 [codec_formal_prove] DONE (PASS, rc=0)
SBY 10:43:44 [codec_formal_cover] DONE (PASS, rc=0)
SBY 10:43:44 [period_formal_prove] summary: successful proof by k-induction.
SBY 10:43:44 [period_formal_prove] DONE (PASS, rc=0)
SBY 10:43:46 [period_formal_cover] DONE (PASS, rc=0)
SBY 10:43:52 [top_formal_prove] summary: successful proof by k-induction.
SBY 10:43:52 [top_formal_prove] DONE (PASS, rc=0)
SBY 11:10:40 [top_formal_cover] DONE (PASS, rc=0)
```

These proofs leave SRAM contents and pad inputs arbitrary. They say the engine executes any table correctly. They do not say a particular protocol table is right, and they say nothing about analog timing.

## Routed netlist equals the RTL

[`verification/post_pnr.py`](../../verification/post_pnr.py) compares the RTL with the routed netlist whose hash is in [SIGNOFF.md](SIGNOFF.md). It pairs every flip-flop, exposes all four SRAM interfaces, and asks Yosys SAT for any difference after reset or in one step.

```text
Bijection including clock edge, DFFs 3829
exit 0
```

`build/base.log` (reset) and `build/proof.log` (induction) each end with:

```text
SAT proof finished - no model found: SUCCESS!
```

The count is 3,829 rather than the 3,890 placed flip-flops because both sides merge duplicated synchronizer and fanout copies before pairing. The induction assumes each lane has a nonzero frame width, which the same proof shows reset and every step preserve. SRAM read data is an unconstrained input shared by both sides. The check is Boolean. It does not cover delay.

## The timing fix changed no cycle

Commit `60198ea` restructured logic to close timing. [`verification/v2_identity.py`](../../verification/v2_identity.py) proves it equal to its parent `ec9f06b` on every clock.

```text
3827 old registers, 3865 new registers, 50 new or replicated, 32 compared only while valid
Every clock: proved (yosys exit 0)
Reset: proved (yosys exit 0)
exit 0
```
