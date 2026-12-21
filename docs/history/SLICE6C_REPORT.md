# Slice 6C physical and functional verdict

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

**Do not promote this branch.** Both authorized cloud builds failed slow-corner setup. GitHub skipped Precheck, hosted GL simulation and viewer on each. No Precheck score exists. Docs and Test passed on each. No constraint was relaxed and no failing path was waived. The experimental timing macros remain outside production.

## Physical measurements

| Build | Setup failures | SS worst / TNS ns | Hold failures | FF worst hold ns | Non-fill die / core | VPWR drop / VGND rise mV |
|---|---:|---:|---:|---:|---|---|
| [Run 1 d4d79be](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50176055573) | 1 | −0.105127 / −0.105127 | 0 | +0.141562 | 66.4220% / 67.3611% | 0.262 / 0.271 |
| [Run 2 6a54e5c](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50192663531) | 38 | −2.407763 / −31.627043 | 0 | +0.153550 | 66.4064% / 67.3454% | 0.357 / 0.422 |

| Build | Corner | Setup worst ns | Setup TNS ns | Hold worst ns | Hold TNS ns |
|---|---|---:|---:|---:|---:|
| 1 | FF | 6.953253 | 0 | 0.141562 | 0 |
| 1 | TT | 4.841305 | 0 | 0.293173 | 0 |
| 1 | SS | −0.105127 | −0.105127 | 0.558241 | 0 |
| 2 | FF | 7.654944 | 0 | 0.153550 | 0 |
| 2 | TT | 4.601694 | 0 | 0.312211 | 0 |
| 2 | SS | −2.407763 | −31.627043 | 0.577164 | 0 |

The reports use FF 1.32 V −40 °C, TT 1.20 V 25 °C and SS 1.08 V 125 °C. Both layouts have zero KLayout DRC, routing DRC, illegal overlap, Netgen LVS, antenna, max-capacitance, max-fanout, max-slew and power-grid violations. The existing Magic abstract-layout diagnostic emitted 15 and 18 markers respectively. Independent GDS checks reconciled all markers. Those raw counts remain visible. IR figures describe standalone tile estimates.

## What the two repairs changed

1. The old and new byte paths are equivalent. Both push operations capture the pre-shift RX byte. The shift itself is unchanged. Commit-valid still controls all writes and forwarding. The model mirrors that order. The separate byte SAT proof includes all frame widths and both directions. The full-lane Yosys checks compare against 616d8cd and permit the private invalid staging byte to differ. The two runs proved 842/842 and 817/817 comparison points respectively. Bitwuzla also proved forwarding and the shadow comparator invariants.
2. In the old FF report each of the six failing SRAM input nets already had two hold cells. SRAM capture clock arrival lagged launch by 133–146 ps. The worst REN path arrived at 1.100605 ns against 1.182112 ns required. OpenROAD inserted 4,348 hold buffers after CTS and 16 after global routing. Its estimated hold slack ended at +51 ps with a 50 ps target. The log warned about setup optimization, but the hold pass met its estimate. There is no evidence of a skipped net or placement blockage. The remaining risk was clock skew and insufficient margin for post-route extraction.
3. Hold optimization targets changed from 50/50 ps to 100/170 ps after CTS and global routing. Setup repair still targets 2 ns. The real signoff period remains 16.666 ns. The two builds inserted 4,998/339 and 4,863/392 hold buffers in those passes. All six original hold and both original setup failures disappeared.
4. Run 1 exposed a new input path from uio_in[0] through the shadow response logic to wdata[2][12], a trace mismatch bit. Run 2 precomputed faults under both observed levels and selected at the end. That input endpoint cleared. The new layout regressed elsewhere. All 38 failing starts are cfg_lfsr_en. The worst endpoint is remaining[5], with 18.058399 ns Q-to-D over 48 cell arcs including 17.882564 ns in cell increments. Destinations include 17 witness bits, nine recorder count bits, eight counter bits, two SRAM write-data bits and two recorder control flags.
5. The feature branch retains the last tested RTL. The Arena uses the better physical candidate, Run 1, and labels both outcomes. No timing-closed netlist exists for this task. Start the next experiment from d4d79be. Separate the per-lane EQ mode select from the late mismatch and recorder controls, with local mode registers updated while stopped. Check STOP-to-GO behavior, exact trigger alignment and same-edge cancellation. A new routed run is needed to judge any change. Do not treat either failed layout as a release.

## Verification and Arena

Both revisions passed 58 pytest tests, 259,072 lockstep fuzz cycles, 302,234 checked pin rows, four induction tasks, four cover tasks, 100/100 mutations and Verilator Wall lint. Yosys reported 14,627 and 14,589 generic cells respectively, each including 3,380 flops. Each of four macros had 44 registered inputs and 111 constant non-clock inputs, with zero registration violations.

Each routed netlist passed 16 streaming decoders, eight autonomous programs, the reactive responder and 2,000 unseen transactions for each of the two deep targets in local zero-delay simulation. Each matched all 76,000 held-out symbols. Both IHP functional model cross-checks passed 14,129 rows. The two runs produced identical burst, host and CAM JSON, recorder dumps, probe results and deep learner transcripts.

The reactive responder uses four CAM slots, four SRAM rows and one lane. At three clocks per edge the cold path missed 4,096/4,096 one-clock deadlines, while still returning all correct values two clocks later. The hot path missed zero, including a separate 4,096-edge run at one edge per clock. Stimulus and response are shown as two displayed traces. This is a digital response test, not a measured SPI rate.

The verification generator explores the mystery device after learning, saves an access sequence per reachable state, then applies both inputs from each state with reset between tests. Thus every reachable nonzero output must occur. An unreachable nonzero edge is shown separately as a direct fixture check and excluded from the match count. The browser cannot reach it from S0. The 1,000-machine test independently checks coverage and minimality, plus explicit unreachable and empty-window examples. The exported page passed offline interaction, JSON, script, resource and mobile checks.

## Timed simulation

Both routed netlists passed all three corner replays with zero mismatches on 19,389 clocks each and zero annotation warnings or errors. The measured clock probe delays matched each expected cell-plus-wire delay. The trial on the older 6B archive exposed missing middle fields in temperature and voltage metadata. The compatibility layer normalizes those headers before the reported tests.

| Run | FF / TT / SS probe ps | Raw IOPATH records | Scalar annotated paths | SRAM arcs | Interconnect records |
|---|---|---:|---:|---:|---:|
| 1 | 163 / 241 / 370 | 83,527 | 57,101 | 128 | 61,146 |
| 2 | 177 / 254 / 378 | 84,319 | 58,229 | 128 | 62,272 |

The host captures a real RTL execution of an eight-byte 8N1 burst (5,372 clocks including configuration) followed by Target E L* discovery (14,017 clocks). The 5-state discovery used 34 membership queries, 2 equivalence rounds and witness 1378112 for input 001. The timed bench replays that fixed transaction sequence, comparing output enables, all status/reply bits and driven pad data on every cycle. It does not adaptively relearn against the delayed circuit. It applies inputs at the falling edge and samples 8.332 ns after each rising edge.

The Icarus compatibility layer uses the extracted final SDF files, the corresponding routed netlist, Liberty-derived functional cell models and the functional SRAM model. It selects minimum FF, typical TT and maximum SS fields. It emits per-instance scalar IOPATH annotations for $sdf_annotate with -gspecify, applies per-sink INTERCONNECT and per-bit SRAM CLK-to-Q delays via delayed assignments, and combines duplicate conditional arcs with a per-transition maximum. Missing rise values on the reset-to-zero arc use zero. Header fields with identical limits use that value. The probe checks the actual sum of the extracted clock-buffer and input-wire delays against simulation. The harness rejects annotation errors and warnings.

These are SDF-derived delay replays with explicit compatibility conversions. Icarus does not enforce the SDF setup/hold, recovery or pulse-width checks here. Conditional path merging and inertial wire modeling are approximations. These results cannot override STA or stand in for hosted GL simulation. No silicon measurements were taken.

## Reproduction

Use OSS CAD Suite on PATH. Fetch the GDS_logs artifact for the chosen run. Use the SG13CMOS5L TT Liberty and IHP stdcell and UDP source directories described in docs/SLICE6_REPORT.md. Build the replay vectors with the corresponding RTL checkout. Use the updated verification tools from the feature tip for both archives. The old lane used by the equivalence test requires git history at 616d8cd.

~~~text
python -m verification.rx_identity
python -m sim.fastpins
python -m verification.timed_vectors
python -m verification.routed GDS_logs.zip LIB_DIRECTORY VERILOG_DIRECTORY
python -m sim.fastpins build/routed.v
python -m sim.test_reactive_cam build/routed.v
python -m verification.sdf_replay GDS_logs.zip fast
python -m verification.sdf_replay GDS_logs.zip typ
python -m verification.sdf_replay GDS_logs.zip slow
python -m verification.routed_budget GDS_logs.zip
python docs/audit_sram_markers.py GDS_logs.zip
python -m verification.build_arena inputs/arena-c1
python -m verification.check_arena docs/arena/index.html --browser
~~~

The budget command must exit 1 on each failed archive. Arena inputs are supplied in the evidence ZIP. Its validation uses Node and optionally Playwright with Edge. The generated HTML itself has no installation requirements.
