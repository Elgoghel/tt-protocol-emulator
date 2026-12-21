# Phase 6 verification record

**Ready for owner review.** The digital implementation remains at `144c159438749040406d4b266bf9345289d5a434`. The [frozen manifest](../FROZEN_SILICON_MANIFEST.json) covers 17 files under src, the routed netlist and the submission GDS. No hardening or Precheck run was started in Phase 6. This record supersedes the tool availability notes in the [earlier report](FINAL_MARATHON_REPORT.md).

## Check the results

From a local copy of the evidence revision, run `python verify_submission.py --quick`. Open [Signal Lab](../arena/index.html) locally. Adjust a state, run X-Ray, then compare the output with the learned graph. Download the recovered fixture files below the interactive view. The [judge log](../phase6/judge.log) records 9.86 seconds for quick verification with cached inputs. The live test used 1,000 random custom machines and 3,199,676 compiled clocks including initialization and UI examples. All 30 downloads matched the recovered files.

| Ubuntu check | Result |
|---|---|
| [Native Verilator and Emscripten](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50556203327/job/155996055703) | 35,073 post-reset cycles, 363 distinct output words, zero mismatches |
| [sigrok-cli and libsigrokdecode](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50556203327/job/155996056110) | 45 VCDs, 80 timing channels, 39 field views |
| [Recovered Verilog to OpenSTA](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50556203327/job/155996055902) | 10 recovered machines, 20 passing input paths at TT |

[Original packaged CI artifacts](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50555369088) · [Native comparison](../../scripts/parity.cjs) · [Decoder transcripts](SIGROK_VERIFICATION.md) · [Verilog, SDC and certificates](RECOVERY.md) · [Metrology](METROLOGY.md).

## Scope and method

The Ubuntu jobs validate the Git source bytes against the freeze before running. The Windows working copy has a mixture of LF and CRLF inherited from Git. Canonical comparisons there use LF. Clean verification clones disable line ending conversion and check raw bytes. The manifest lives in the later evidence commit. The software and documentation are allowed to change independently of the silicon.

The WASM binary SHA-256 is `2a46bc8a2474d05ebd6fbacd3d9a08a24583728fc8e0d04ee3135f60e15b2e69`. Both native and WASM use the same Verilated source and simulated SRAM models. The bridge returns uo_out, uio_out and uio_oe each cycle. The Ubuntu Verilator runtime has no WASM processor spin hint. The build changes just that hint in a temporary single-thread runtime copy. Ubuntu Verilator 5.032 emitted three [UNOPTFLAT diagnostics](../phase6/verilator.log) for feed-forward bit chains represented as vectors. The simulation build records these, rejects any other Verilator warning and checks native parity. The separate OSS CAD lint and synthesis checks still run. The packaged glue trims whitespace and substitutes a neutral virtual environment. The binary is unchanged.

The lab writes the selected machine to lane 1 through host commands. Lane 0 launches query prefixes. Replies come from the compiled lane 1 pin. The driver then programs the learned machine and checks its replies on all reachable transitions. The host manages L*, the product search and its modeled witness, not a physical target. The interactive baud and ideal phase displays are software illustrations. The evidence tab shows separate routed results. Missing WebAssembly enables a labeled JS fallback. An injected module failure instead stops the experiment.

The initial Ubuntu runs exposed an incorrect resolved 1-Wire export, decoder option differences and incomplete framing. The strict rerun verifies timings before adding field-specific context. Six formats have timing-only upstream coverage. The [decoder report](SIGROK_VERIFICATION.md) lists the field boundaries and checks. No complete interoperability claim follows from those comparisons.

The five saved targets and five new targets seeded from [Quicknet round 34973207](https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971/public/34973207) passed 20,000 transactions of 31 bits each. The drand-client 1.4.2 check printed `Quicknet BLS verification and pinned response match 34973207` and exited 0. The round follows the Git timestamp by 38,398 seconds. This establishes a post-freeze seed. The challenge generator was not preregistered. D and E use extra modeled phase shifts to span the original software fixtures. [Recovery notes](RECOVERY.md) detail those assumptions and the supplied positive examples for D.

The worst 1.8 ns fixture residual remains +243 ps. Differential timing uses two measurements through the same path. At 1,024 shots per threshold per tap, p95 absolute error ranged from 3.253 to 6.201 ps in the nine paired comparisons. At 64 shots the worst case was 21.742 ps. The simulation requires a known jitter scale, stable shared path and a 1,000 ps external epoch for the eye. No one-way TX accuracy, physical-device recovery or fabricated-chip measurement is claimed.

## Combined local verification

```sh
python verify_submission.py --full
```

The expanded suite ran in a clean LF clone of `59c7b4b` with only the frozen submission archive, GDS logs, macro LEF and pinned Liberty input staged under build. [Expanded transcript](../phase6/expanded.log) · **exit 0, 1,137.9769747 s wall time**. The CLI itself printed `PASS in 1137.50 s`. The eight parallel tasks write separate simulation and solver products. Their output sometimes interleaves in the transcript. Machine paths are replaced with variables and trailing spaces are trimmed. After this checkout the evidence page gained the upstream coverage labels, differential statistics table and two browser fallback checks. The final judge and browser runs cover those changes independently.

The original suite ran from a separate clean LF clone of `4d738ec`. [Baseline transcript](../phase6/baseline.log) · **exit 0, 3,913.9250155 s wall time**. The CLI printed `PASS in 3913.39 s`. That version replayed the three corners sequentially and predated the Phase 6 tests. The runs overlapped on the same host, so these times do not measure isolated speedup.

| Check | Expanded result |
|---|---|
| Regression | 62 passed |
| Formal | 5 induction and 5 cover passes |
| Mutation | 131 / 131 killed |
| SAT | 3,807 paired FFs, reset and transition obligations passed |
| Routed exercise matrix | 42 exercises in 13,408,108 clocks |
| Timed simulation | 27,767 clocks per corner, 0 mismatches and 0 annotation warnings |
| Receiver fixture | 137 / 83 ps recovered on 128 edges per corner |
| Routed live FIFO | 59,215 pin rows |
| Regenerated experiments | No tracked Phase 6 data drift |
| Post-route structure | 543 cells and 378 increasing steps |

Windows reported ABC temporary file locks during cleanup, Yosys memory lowering messages and compiler macro redefinition warnings in the Verilator runtime. Both synthesis and the independent gate equivalence check passed. None of those diagnostics is an SDF annotation warning.

## Inputs and reproducibility

The quick command needs Python with assertions enabled, Yosys, Icarus and Node. With a fresh checkout, set up GitHub CLI authentication to download the unexpired submission artifact or supply `build/tt_submission.zip`. The quick check uses a cached or hash-verified TT Liberty input. The late-stage evidence package includes the cache. The quick command checks stored solver outcomes, executes a short gate replay and validates the packaged evidence.

Full additionally needs Git history through the frozen commit, the [archived inputs and OSS CAD dependencies](FINAL_MARATHON_REPORT.md), NumPy, SciPy, KLayout Python, pytest and Playwright with Edge. Run it in a clean clone of the evidence branch. It rebuilds simulated models, the CDF study, recovered RTL and checks. The CI-only toolchains run separately. Use [the dedicated workflow](../../.github/workflows/frozen.yaml) for those versions. The full suite never requests cloud routing.

The protected `cmos5l` branch and its Slice 6D tag stay at `b80f3df5c4acebfe67d8106aa3a30b54bebae798`. Only cmos5l may deploy Pages. The work is confined to slice7-subcycle. The existing design tags were not pushed. A temporary exclusion for slice7-subcycle on the GDS push trigger let the Ubuntu verification jobs run independently. The final evidence commit restored the original trigger with `[skip ci]`. Future ordinary pushes can start GDS again. The last GDS run for this branch remains [50489435167](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167). No promotion or publication to Pages is included.
