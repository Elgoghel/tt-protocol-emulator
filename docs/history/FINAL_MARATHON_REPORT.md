# Frozen submission review

This historical report covers Phases 1–5. See [Phase 6](PHASE6.md) for the current WASM engine, upstream decoder coverage, differential timing study and recovery tests.

**Decision — ready for owner review of the digital layout.** [Frozen design](https://github.com/Elgoghel/tt-protocol-emulator/tree/144c159438749040406d4b266bf9345289d5a434) · [GDS, Precheck and hosted gate-level simulation](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) · [tests](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435199) · [documentation](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435152).

The cloud flow passed at 60 MHz. The frozen design stayed within the 74% die limit. The review compares a routed design with a model, with no fabricated silicon or lab measurements. No merge, public site deployment, external-device experiment or additional build is part of this handoff.

[Technical paper](TECHNICAL_PAPER.md) · [LEC](POST_PNR_LEC.md) · [Signal Lab](../arena/index.html) · [captures and VCD links](SIGROK_VERIFICATION.md) · [manifest](../FROZEN_SILICON_MANIFEST.json) · [command ledger](../signoff8/final.txt).

## 1. Build lineage

Phase 1 [Build 10](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50478585593) passed at local tag `slice7b-subcycle-green`, 87921ed8c5d6c5e7aa59e0ef759c4c550b2fb18b. No contingency Build 11 was needed. The NOR input nets each had exactly one sink in both examined DEF stages. The FF report contained no match in its first 1,000 paths through +189.402 ps. That truncated report did not certify the entire interval through +250 ps. The actual post-route timing check passed across all corners.

| NOR pin | Driver | Projected pF | SS upper-grid slew ns |
|---|---|---:|---:|
| A | _26233_ | 0.0088658 | 0.792906 |
| B | _26235_ | 0.006108811 | 0.835651 |
| C | _26239_ | 0.00649579 | 0.801233 |
| D | _26240_ | 0.005499175 | 0.835651 |

Limits were 0.3 pF and 2.5074 ns. Build 10 kept fanout4626 as buf_8 and _26241_ as nor4_2. Placement and routing preserved both. RTL and the timing island were unchanged for this repair. Routing, KLayout, illegal overlaps, LVS and electrical violations were zero, with 20 abstract markers reconciled. Non-fill occupancy was 70.1628%. VPWR / VGND drops were 0.398 / 0.344 mV. TX / replica averages were 13.160625 / 13.202019 µm. All 543 structures and 378 increasing steps passed. FF, TT and SS rising / falling residuals were +16 / +63, +24 / +96 and +154 / +230 ps. Precheck passed 10/10 and hosted GL passed 1/1.

Revision 1c32b2c removed generated instance references before the live-field changes. Phase 2 used one of two builds. Local tag `slice8-frozen-silicon` points to 144c159438749040406d4b266bf9345289d5a434. The only later commit is evidence and verification. Both tags stay local. The protected branch and `slice6d-4sram-green` remain at b80f3df5c4acebfe67d8106aa3a30b54bebae798. Only cmos5l may deploy Pages.

## 2. Frozen artifacts and static timing

| Artifact | SHA-256 |
|---|---|
| Submission GDS | 292651ccdbd981a3d5eddaf8e01e3b68acc28f217755c40e2cbf7e717d4ea08e |
| Raw routed Verilog | 6a763b3b5fdd72c5a50c4720bcedeb08ced18ec5eb97871f6f10e140bad7fd6c |
| Sorted source digest list | 761d35ab7c50e5e6738ff703da6496728e94add674895c13fd4cd466e3206668 |

Each source row contains its lowercase Git blob content SHA-256, two spaces, the path and LF. The manifest includes all individual digests. Raw netlist and GDS bytes are checked before simulator preparation.

| Build | Corner | Worst setup ns | Worst hold ns | Setup / hold WNS ns | Setup / hold TNS ns | Violations |
|---|---|---:|---:|---:|---:|---:|
| 10 | FF | 3.378921238444937 | 0.1566076201935807 | 0 / 0 | 0 / 0 | 0 / 0 |
| 10 | TT | 2.523855862405172 | 0.35638959458983865 | 0 / 0 | 0 / 0 | 0 / 0 |
| 10 | SS | 0.14606094525057123 | 0.6199989586107735 | 0 / 0 | 0 / 0 | 0 / 0 |
| Frozen | FF | 3.336573778374387 | 0.14240709015088931 | 0 / 0 | 0 / 0 | 0 / 0 |
| Frozen | TT | 2.4698261912499104 | 0.35911363788010014 | 0 / 0 | 0 / 0 | 0 / 0 |
| Frozen | SS | 0.27972647212524115 | 0.6325178337905046 | 0 / 0 | 0 / 0 | 0 / 0 |

WNS is clipped at zero here. The positive numbers are actual worst slacks. The [worst SS path](../signoff8/paths.txt) runs from subcycle.send to uio_out[0]. [Final metrics](../signoff8/budget.log) show 71.302907% die and 72.3111% core utilization, 0.425 mV VPWR and 0.389 mV VGND worst drops.

| Frozen check | Result |
|---|---|
| Routing DRC, M3 / M4 interior crossings, M4 shorts | 0, 0 / 0, 0 |
| Illegal overlaps, KLayout DRC, Netgen LVS | 0, 0, 0 |
| Max cap / fanout / slew, antenna pins / nets, grid violations | 0 / 0 / 0, 0 / 0, 0 |
| Raw Magic DEF/LEF | 16 markers, all [reconciled on GDS](../signoff8/audit.log) |
| [Tiny Tapeout Precheck](../signoff8/precheck.md) | 10/10 PASS |
| Hosted gate-level | TESTS=1 PASS=1 FAIL=0 SKIP=0 |

## 3. Extracted timing

[Extraction](../signoff8/chain.txt) matched 64 TX buffers, 63 muxes, 208 replica buffers and 208 sample muxes. The independent [sweep](../signoff8/deskew.txt) measured 378 positive steps, zero ties, zero reversals and zero relative graph error on the integer ps grid. TX mean / max were 13.523515625 / 20.46 µm. Replica mean / max were 13.190889423076923 / 20.76 µm. Calibration returned 314 / 192 / 110 taps per cycle with no nominal saturation. The forced out-of-range case asserted its flag.

| Edge | Mean / min step ps | Peak DNL / INL ps | Span ps | Signed residual ps |
|---|---:|---:|---:|---:|
| FF ↑ | 49.921 / 38 | 11.921 / 23.254 | 3145 | +18 |
| FF ↓ | 48.365 / 39 | 9.365 / 21.032 | 3047 | +72 |
| TT ↑ | 77.762 / 60 | 22.238 / 40.524 | 4899 | +128 |
| TT ↓ | 74.365 / 60 | 14.365 / 30.032 | 4685 | +194 |
| SS ↑ | 127.810 / 100 | 27.810 / 63.810 | 8052 | +168 |
| SS ↓ | 121.508 / 96 | 25.508 / 53.175 | 7655 | +243 |

The 1.8 ns fixture leaves +243 ps at worst versus +230 ps for Build 10 and +91 ps reported for Build 9. This precludes a uniform sub-100 ps accuracy claim. The separate receiver fixture recovered the injected 137 / 83 ps setup / hold parameters on 128 edges per corner. Those are testbench parameters.

| SDF replay | Clock probe | Nonzero interconnect | Clocks | Mismatches | Annotation warnings |
|---|---:|---:|---:|---:|---:|
| [FF](../signoff8/f1timedfast.log) | 237 ps | 40167 | 27767 | 0 | 0 |
| [TT](../signoff8/f1timedtyp.log) | 321 ps | 40766 | 27767 | 0 | 0 |
| [SS](../signoff8/f1timedslow.log) | 467 ps | 41173 | 27767 | 0 | 0 |

Each run contains 5,372 UART, 14,017 L*, 750 SPI, 5,454 CAN and 2,174 USB clocks. The Icarus adapter merges duplicate conditional paths by maximum edge delay and models net delays explicitly. The archived SDC host phase drives at +3.334 ns and samples at +13.332 ns. See the [paper](TECHNICAL_PAPER.md) for limitations.

## 4. Functional evidence

- The [post-route proof](POST_PNR_LEC.md) pairs all 3,807 registers by polarity and signal. Two Yosys SAT obligations passed with SRAM terminals exposed. The proof assumes common state at initialization and models Boolean delays as zero.
- The [lockstep run](../signoff8/s8finalchecks.txt) verified 259,072 codec and prefix clocks in 302,237 pin rows. A separate routed test passed 59,215 pin rows with 72 live protected fields plus empty/full fault cases. [Live fields](LIVE_FIELDS.md) documents the register interface.
- The [42-exercise matrix](SIGROK_VERIFICATION.md) contains 31 Fixed Waveform Playback, seven host-framed tests, three live FIFO fields and one CAM response. The final [transcript](../signoff8/matrix.txt) covers 13,408,108 clocks. The [reactive control](../signoff8/reactive.txt) missed 4,096 / 4,096 deadlines with SRAM alone and zero with four CAM entries.
- The paired transmit fixture originated both payloads locally and confirmed CRC changes. The requested external interception and frame forgery path was excluded. The edge sweeps run separately. No external forwarding, packet rewriting or live third-party equipment was tested.
- The [three token fixtures](../signoff8/learn.txt) learned 7 / 6 / 8 states with 170 / 110 / 145 MQs and 3 / 2 / 3 EQ rounds. They used 14 / 12 / 16 entries. Sampled minimum margins were 150 / 203 / 150 ps. [D and E](../signoff8/deep.txt) used 20 / 10 entries. Each of the five fixtures passed 2,000 unseen 19-symbol transactions and one 512-cycle fault capture. The host runs L*, drives the routed gates, reads back commands and applies the six lane 0 curves to simulated timing windows. This does not measure a physical peripheral.
- Signal Lab has a JavaScript discovery tab and a frozen capture tab. Emscripten and sigrok-cli were unavailable. Both [WASM](../../scripts/build_wasm.sh) and [sigrok](../../scripts/verify_sigrok.sh) recipes passed Bash syntax checking only. Upstream annotations and a compiled in-browser RTL engine remain unverified.

## 5. Reproduction

Run from the repository root with Python without optimization, OSS CAD Suite on PATH and Node.js available. Use the evidence revision on slice7-subcycle for the judge commands. The freeze tag identifies the design before the judge tools were added.

```sh
python verify_submission.py --quick
python verify_submission.py --full
```

Quick reads `build/tt_submission.zip` or downloads the named GitHub artifact with authenticated gh while it remains available. The TT Liberty file is cached under build or fetched from the pinned IHP revision and hash checked. Quick regenerates gate bindings, runs 348 pin rows, checks recorded proofs, physical identities, curve order, VCD digests and the offline lab. The measured time excludes downloading dependencies.

Full additionally requires `build/GDS_logs.zip` from run 50489435167 and `build/macro.lef` with SHA-256 6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd. Override the paths with `--submission`, `--gds-logs` and `--macro-lef`. Install KLayout Python bindings 0.30.14, pytest and Playwright with Edge. Use the tested Windows OSS CAD environment with VERILATOR_ROOT, a C++ compiler, Yosys, sby, Bitwuzla, Icarus and Verilator. Run this in a clean Git checkout. Full repeats local checks against the archived route. It does not request a cloud build. The campaign ran the component commands individually, with independent timed replays in parallel. The combined --full invocation has not been separately timed or qualified.

## 6. Final command results

[34 recorded component exits](../signoff8/final.txt) were zero, including 62 pytest passes, 131/131 mutants killed, five induction proofs and five cover runs, synthesis, registered SRAM checks, route inspection and SAT. The first quick integration check caught inconsistent CRLF treatment in evidence digests. Both producer and verifier now normalize line endings. An isolated copy passed the browser and judge checks. A deliberate source mismatch in the disposable copy was rejected. The working design has no source change since the tag.

The following final commands ran after embedding the new proof summaries. The Git whitespace check also printed working-copy line-ending notices.

```text
$ python verify_submission.py --quick [.]
Recorded formal 10/10 and two SAT obligations PASS
protected fields 3 underflow and overflow checked
HTML, inline JS, offline links, 42 exercises + CAM control, 2560 words, 378 steps, 131 mutants, 10 formal logs PASS
PASS in 10.00 s
exit 0 (10.25 s) 00.txt
$ python -m verification.check_arena docs/arena/index.html --browser [.]
1000 custom machines, minimality, empty window PASS
HTML, inline JS, offline links, 42 exercises + CAM control, 2560 words, 378 steps, 131 mutants, 10 formal logs PASS
Offline browser, custom 8-state run, all evidence tabs and mobile width PASS
exit 0 (5.78 s) 01.txt
$ git diff --check [.]
exit 0 (0.12 s) 02.txt
```

### Synthesis diagnostic

Windows reported file locks on temporary Yosys ABC output.blif files during the original run and a repeat. Both synthesis processes exited 0. The repeat included ABC results, emitted the netlist and passed check -assert. The log ended with four unique warnings from memory lowering and zero reported design problems. The separate gate SAT proof uses the actual cloud netlist.

```text
$ python -m verification.synthesis
sram0: 155 non-clock input bits, 44 registered, violations=0
sram1: 155 non-clock input bits, 44 registered, violations=0
sram2: 155 non-clock input bits, 44 registered, violations=0
sram3: 155 non-clock input bits, 44 registered, violations=0
generic logic=16619 FF=3832 SRAM=4
tx: preserved 64/64
ref: preserved 208/208
mux: preserved 63/63
sample: preserved 208/208
exit 0 (15.34 s) 00.txt
```
