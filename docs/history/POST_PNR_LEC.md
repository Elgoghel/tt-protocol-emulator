# Post-route logical equivalence

**PASS on 144c159438749040406d4b266bf9345289d5a434** under the synchronous digital model below. The [manifest](../FROZEN_SILICON_MANIFEST.json) binds the gate source, layout and RTL. The gate SHA-256 is 6a763b3b5fdd72c5a50c4720bcedeb08ced18ec5eb97871f6f10e140bad7fd6c before any simulation bindings.

## Reproduction

From the repository root, use the [quick preparation](FINAL_MARATHON_REPORT.md) followed by the proof.

```sh
python verify_submission.py --quick
python -m verification.post_pnr
```

[Driver](../../verification/post_pnr.py) · [Liberty adapter](../../verification/routed.py) · [command transcript](../signoff8/finalfields.txt) · [reset SAT log](../signoff8/base.log) · [induction SAT log](../signoff8/proof.log)

```text
Bijection including clock edge, DFFs 3807
exit 0 (143.67 s) 06.txt
```

Each Yosys SAT log contains the exact verdict below. Logs retain solver output with local paths redacted and trailing spaces removed.

```text
SAT proof finished - no model found: SUCCESS!
```

## What was compared

The TT Liberty hash is 34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad. Yosys emits Boolean models for the routed cells. The adapter orders wrapper pins for positional benches and explicitly opens unused clock-load outputs. Delay buffers and muxes remain in the logical design. For each side the driver asserts four memories, exposes their ports, checks that no instance remains, flattens logic, maps memories, unmasks FF enables and splits buses. SRAM read outputs become common unconstrained inputs. The comparisons include memory address, data and control inputs.

The proof uses a Yosys SAT miter with explicit register correspondence. A name-driven equiv_simple trial on the earlier layout left unmatched logic and an unreachable zero frame width. No credit is taken for that trial. The final driver requires identical state keys, width and clock polarity, including the replica launch FF. It fails if a register is missing.

1. From common arbitrary register values, apply two rising reset edges separated by a falling edge. Compare every state bit after the sequence. Inputs are shared across the two models at each step.
2. Cut all state bits. For each lane the configured five-bit frame width must be nonzero. Prove that reset establishes this condition, that it is preserved and that under it no external output, SRAM input or next-state bit differs for any common state and input. The miter is generated with `miter -equiv -make_outputs -flatten`. Both runs use `sat -verify -prove bad 0`.

The result establishes transition equivalence after the stated initialization. It assumes common initial contents for state that reset leaves untouched. It does not prove independent power-up convergence, SRAM internals, four-state X propagation, metastability, glitch behavior or equality of analog delays. The [STA](../signoff8/budget.log) and [timed replay](../signoff8/f1timedslow.log) address separate questions.
