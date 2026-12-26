--- HANDOFF REPORT ---

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](PROGRAMMING_V3.md).

# Slice 5 overnight verification · 17 December 2026

**Ready for a supervised four-SRAM CI trial. Electrical signoff remains open.** All six public jobs passed on the two-SRAM checkpoint. The final OpenSTA electrical checks still report two SRAM outputs above 64 fF. No new design has been published.

The local four-SRAM core passed 55 pytest cases, 100,000 fast-path fuzz clocks, 64 blind rate tests, three induction proofs, 16 cover points and 45/45 mutations. RTL and generic gates each completed the same 3,000 unseen timed transactions without mismatches. The 44.58% raw area estimate excludes both experimental timing islands. No physical picosecond precision is claimed.

| Gate 1C job | Verdict |
|---|---|
| GDS | PASS |
| Tiny Tapeout precheck | PASS, 10/10 checks including SG13CMOS5L DRC |
| Hosted gate simulation | PASS, uart_loopback |
| Viewer | PASS, public |
| Test | PASS |
| Docs | PASS |

The cloud run was triggered before the overnight instructions took effect. No pushes, merges, visibility changes or changes to the cmos5l branch were made during this mission.

## Gate 1C physical audit

Only the two-lane checkpoint ran in the cloud. [GDS and downstream jobs](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50012708195), [test](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50012708358), [docs](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50012708255) and the [public viewer](https://elgoghel.github.io/tt-protocol-emulator/) all belong to acb0dbf. The Pages index and tinytapeout.oas each returned HTTP 200. The hosted gate test was one UART loopback smoke test. It did not exercise the four-lane branch.

| Check | Observed result |
|---|---|
| Final design utilization | 23.1274% |
| Two FS macro lower left coordinates (µm) | (228.16, 3.78), (947.52, 3.78) |
| Setup / hold worst slack | +4.807202 / +0.082132 ns |
| Setup / hold WNS and TNS | all 0 ns |
| Detailed route, KLayout, illegal overlap, Netgen LVS | 0 / 0 / 0 / 0 |
| Antenna nets / pins | 0 / 0 after 23 diodes |
| Power grid | 0 final violations. VPWR and VGND connected after SRAM stripe extension |
| Reported static drop | VPWR 0.185 mV, VGND 0.198 mV, 4.65 mW estimate |
| Fanout / slew / capacitance violations | 0 / 0 / **2** |
| Magic abstract DRC | **21** nonfatal, investigated against the GDS |

Initial power-grid diagnostics precede the custom stripe step. The completed-grid and final IR reports both confirm connectivity. Static IR uses estimated source placement because VSRC_LOC_FILES was absent. It cannot validate transient noise in the timing island.

The GDS SHA-256 is `cb37313bad70aef7e35d0f79a4acb5c826119dc514c221f62107ecbdac3a9300`. The original Gate 1B diagnostic stopped on an unexpected M2.e marker. The revision in this branch requires this exact Gate 1C digest and box for that new case. All ten M2.d pin areas had connected metal, the four M2.f and six M3.f locations had no qualifying wide neighbors, and the new M2.e box plus a 1 µm perimeter had two actual M2 fragments with zero pairs below 240 nm. The extended audit passed both original archives. Magic remains enabled and nonfatal under the existing policy. The 21 raw markers remain in the reports.

**Do not sign off the electrical loads.** The implementation fanout limit was 6 and the final limit 8 in all three corners. Every remaining VIOLATED line in final checks.rpt concerns capacitance. Both affected nets have just one sink.

| Output | Limit (fF) | FF | TT | SS | DEF route (µm) | Nominal SPEF (fF) |
|---|---:|---:|---:|---:|---:|---:|
| sram1/A_DOUT[29] | 64 | 71.279 | 70.976 | 70.732 | 286.74 | 66.9399 |
| sram0/A_DOUT[1] | 64 | 65.680 | 65.480 | 65.303 | 459.31 | 62.6104 |

The first sink is wire17, a buf_4 at (1062.24, 211.68) µm. The second is _09102_, an and2_1 at (604.80, 219.24) µm. Try locating a suitably sized receiver close to each affected macro output, then re-extract. Cell names and route lengths can change with the four-lane placement. Preserve the limits and recheck all corners.

## Baseline and boundaries

The local annotated tag `gate1c-checkpoint` and `cmos5l` resolve to `acb0dbf46c4683589f8240d03a80da1631d59189`. All subsequent work is on `slice5-overnight`. No pushes, Pages changes, visibility changes or edits outside the competition project and the Codex scratch/output directory during this mission. The three existing interface proposals in docs/slice5 were captured as historical drafts in the first local commit. The current source and host specification supersede them.

Baseline `python -m pytest -q sim` exited 0 with `49 passed in 36.64s`. The initial remote check needed `gh run list --limit 5 --repo Elgoghel/tt-protocol-emulator` because the implicit repository could resolve to the template. Test and docs had passed, GDS was in progress.

## 1 · Deadlines, cache and tokens

Local commit b7e709f. Legacy behavior is the reset default. Opcode C bit 0 enables fast deadlines, bit 1 emits on each retirement, bits 5:2 select incoming emitters. Opcode 7 programs one of four slots, lowest matching index wins. A host replacing an image must invalidate or rewrite its CAM. EXT_SYNC is a one-cycle low-priority pulse. Multiple sources coalesce and a busy consumer can miss a token. For continuous transfer the receiving lane needs an AUX mask and hot keys. The original event queue buffers two synchronized pin edges with sticky overflow on a third.

The 100,000-clock fuzz comparison included both lanes' state, mask, timer, bit count, driven level, shift registers, CRC, error, queue occupancy, demand and prediction pipelines, token, registered read enable and active address. No mismatches. The directed scripts also checked the following figures.

| Measured quantity | Value |
|---|---:|
| CAM hits across lanes | 52,017 |
| Demand reads | 3,133 |
| Speculative reads | 18,424 |
| Valid prediction retirements | 11,138 |
| Invalidated predictions followed by a demand | 1,013 |
| Consumed tokens | 33,144 |

Prediction at counter 2 hides read latency at counter 0. Only the CAM supports a new dependent action every 16.67 ns. A cold dependent action takes three clocks. SPI launch met the synchronized deadline up to 10 MHz legacy and through 30 MHz hot in the ideal aligned stimuli (including 15 MHz). The two-flop synchronizer, external setup/hold and real pad delays limit physical use. UART TX 0x55 achieved three clocks/bit versus one, a 20 to 60 Mbit/s ideal serializer ceiling. This does not establish a 60 Mbit/s asynchronous receiver. See FAST_PATH.md under slice5 for programming details.

## 2 · Four-lane core

Local commit d5eebd5. A four-bit broadcast mask extends the existing two-bit mask. Reads select the highest addressed lane. Lane outputs use uio 0, 2, 4 and 5. Lane 2 shares IRQ and lane 3 shares the independent observation pad. Leave lane 3 disabled when taking split observations. A shadow-configured lane 2 releases IRQ. Use command 64 hex for upper-lane status. See docs/info.md for the register map.

D1 launches one symbol per clock using two hot EXT_SYNC keys on lane 0. D3 spaces launches by three clocks to accommodate all-SRAM tables. E0–E7 expose the launch count, seed, state and saturating first-failure count. The comparator gates the next launch before its active edge. Reading the count and seed is constant-cost, replay is linear in trace length. The programmed polynomial must also be known. The synchronous test used seed A713 hex and the B400 feedback mask. A clean 257-symbol stream had zero errors. A fault at symbol 93 captured 005D0780 hex and exactly 93 inputs on both RTL and netlist. The four-lane UART/SPI test checked 64 simultaneous frames with independent MISO and MOSI data.

| Macro | X, Y in µm | Orientation |
|---|---|---|
| sram0 | 228.16, 34.02 | FS |
| sram1 | 947.52, 34.02 | FS |
| sram2 | 228.16, 483.84 | N |
| sram3 | 947.52, 483.84 | N |

The conservative core envelope is (2.88, 3.78) to (1721.28, 706.86) µm. X origins differ by 64 column pitches of 11.24 µm. Clearance exceeds the 20 µm preflight halo. Clear channels are 302.72 µm horizontally and 258.48 µm vertically. All eight hook records connect VDD! and VDDARRAY! to VPWR with VSS! on VGND. Aligned pairs share one set of full-height stripes. Projecting the Gate 1B routed DEF through the corrected LEF gave 19 power and 19 ground stripes per macro, 19/17/19 VDD/array/VSS overlaps with intended pin rectangles, zero opposite-rail and obstruction overlaps. This checks geometry only. New placement, vias, IR, antenna, LVS and timing still need the live flow.

**Repaired test issues.** The initial fuzzer fixture expected the shadow OE high. It correctly stayed low. Fixed the fixture and added passive upper-lane tests. A simultaneous RTL replay truncated the netlist input file at 323 SPI frames. Isolated output directories and increased only the gate simulation time allowance, retaining every comparison and all 500 frames.

## 3 · Blind interval acquisition

Local commit 03be83b. Commands F0–F3 arm a two-sample filter after the input synchronizer. F8/F9 return the 16-bit period. FA returns lock, idle, ambiguity, timeout and overrun. This implementation measures whole clocks. The historical Q8 interface in docs/slice5 is a separate proposal. A phase accumulator checks integer multiples within one clock without a divider. A shorter credible interval restarts acquisition. Lock requires six consistent intervals. Longest stable gap estimates idle. Flat or exclusively even longer multiples retain the warning until a distinct odd multiple is observed. Saturation at 65,535 clocks drops lock and sets the quality flags.

64/64 tested rates locked within one clock, 64/64 correct idle estimates, zero discrepancies over 11,664,125 estimator clocks plus 1,044 pin-level host cycles. The host test first expected idle from perfectly alternating input without any gap. That is unidentifiable. A real four-UI gap now precedes the alternating train. All-equal spacing, 2/4 UI and even-only longer-run warnings passed. These patterns do not prove identifiability for arbitrary bus traffic. No passive detector can distinguish all sequences from a slower encoding when the wire contains only multiples of an unknown base period. A too-short accepted glitch can require rearming.

## 4 · Timed discovery

Local commit 218c97c. The compiler sees callbacks, no target tables or timing bounds. Each acquisition reads the hardware estimator, enables a CAM driver and adapts D3 pacing with D4 to the observed period. MQ symbols use a programmed finite shift sequence. The EQ driver uses right-shifting Galois feedback B400. Hardware witness timestamps, state, event and response bits are validated against each replay. A final independent product traversal and partition refinement check the reachable binary Mealy machine. This proves untimed equivalence and minimality for these models. The timing windows are statistical estimates.

| Peer | True/recovered cycles | Idle | MQ | EQ rounds / bursts | Minimal states | Product pairs | Entries / 512 | Unseen transactions / symbols | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A framed parity ACK | 7/7 | 1 | 87 | 2 / 97 | 6 | 9 | 12 | 1,000 / 11,520 | 0 |
| B short/long pulses | 11/11 | 0 | 51 | 2 / 97 | 3 | 3 | 6 | 1,000 / 11,536 | 0 |
| C request + echo | 9/9 | 1 | 47 | 2 / 97 | 3 | 4 | 6 | 1,000 / 11,529 | 0 |

Lane 0 drives, lane 1 switches between monitor and emulator and lane 2 returns a delayed token-qualified echo. The first single-state hypotheses run at one EQ symbol per 60 MHz clock. Larger hypotheses use the SRAM engine with three clocks per EQ symbol. The normalized short/long pulse encoder is part of the B fixture. The experiment assumes a binary symbol adapter and reset boundaries, so it does not establish automatic physical line-code discovery. The first mismatch prefixes were 111110101101, 1000011110 and 100111110. The 3,000 unique holdouts per backend exclude prior complete query words within each target. Both backends replay the same seeds.

| Peer | Command probes | Shots | Mean absolute boundary error (ps) | Maximum (ps) |
|---|---:|---:|---:|---:|
| A | 408 | 4,896 | 36.94 | 78.90 |
| B | 204 | 2,448 | 34.28 | 96.26 |
| C | 204 | 2,448 | 33.97 | 87.51 |

See [every true and estimated boundary](XRAY_GUARDS.md). Each of 24 state/input pairs used 17 distinct codes at each of 5 and 10 mV RMS, 12 shots per code. The receiver uses the SS 11-inverter two-reference sampler with calibrated bins, thermal noise, 20 ps clock jitter and interval-wise supply variation. A logistic 10–90% transition spans 40 ps. A uniform nearest 65.1043 ps command grid is an interpolation assumption. The simulated channel corrupts the peer response on a failed final edge, and the actual hardware shadow counter counts first failures across trials. There is no physical picosecond drive in the top. The readback tap field is five bits, so compilation rounds the higher-ripple eye midpoint to 520.8344 ps increments. Holdouts compare actual emulated output on each symbol and evaluate timing separately from the retired tap read via ED. Wide synthetic eyes and small samples limit the inference about real device error rates.

The final RTL and netlist runs each checked 34,585 timed symbols. The earlier Slice 4 pair added 64,599 holdout symbols per backend. SHA-256 comparison gave byte-identical transcripts across backends for both suites.

Extra 7,981-row lockstep checks at 3, 7, 11 and 257 clocks exposed two Python model omissions. The paced monitor must check retirement only and compare three cycles after launch regardless of symbol spacing. The host fixture also needed to distinguish the pre-edge CSR value from post-edge pins. The regression now checks both including injected faults.

## 5 · Formal verification and fault injection

Local commit 6f57d67. SymbiYosys with smtbmc Bitwuzla proved the lane, top and period configurations by induction. The lane checks shadow OE, witness freeze, CAM precedence, prediction invalidation and countdown, transfer of sampled fields and queue ordering to depth two. The top checks WEN against the prior cycle's complete stopped WRITE and lane mask, all four shadow enables, suppression of a launch on a mismatch and preservation of the failing step, seed, LFSR and witness. SRAM read data is unconstrained. The standalone period checks include reset, saturation, sticky loss indication on overflow and confidence saturation. Its timeout cover starts from arbitrary counter state. The long simulation separately drives the actual 65,535-cycle boundary. Digital proofs do not cover metastability, analog margins or macro behavior.

One initial lane assertion failed in unconstrained startup when an arbitrary prediction tag could conflict with an edge. Queued and fresh edges now explicitly inhibit speculative commit. All properties were retained. The [mutation catalog](MUTATION_REPORT.md) initially scored 43/45. The missing decoder guard was redundant for ordinary valid command sequences. A new combinational assertion checks RUN inhibition even from arbitrary packet-register state. A dedicated lane-0-only FIFO fill caught the other survivor, a misdirected TX push. Final result 45/45 with three passing clean controls. Every mutant ran both a bounded formal check and one or more Icarus tests. A failing compile cannot score. These are selected faults, not a general reliability probability.

## 6 · Isolated macro preparation

Local commit 72fb7e5. Both structural experiments live under src/experimental and are absent from info.yaml, the core synthesis list and the cloud build. The tests verified all pinned Liberty hashes and timing tables at 96.6 ps input slew and 23.4 fF output load, including both NAND inputs. The ring uses one startup NAND and ten inverters. The earlier channel model uses eleven inverters. The line uses 136 buffers and 40 dlygate4sd1 cells. The control logic adds 1,095 and 770 generic cells for ring and line respectively. Neither island is included in the area projection below.

| Corner | Coarse rise/fall (ps) | Fine differential rise/fall (ps) | Ring period (ps) | Nominal half-turns |
|---|---:|---:|---:|---:|
| FF | 560.3310 / 557.4022 | 43.0510 / 59.3932 | 2051.5199 | 16 |
| TT | 514.5990 / 513.5470 | 66.9150 / 87.1390 | 2747.4020 | 12 |
| SS | 544.6710 / 551.9660 | 108.8590 / 135.7300 | 3760.3750 | 9 |

A rising and falling 1.8 ns repeatable loopback calibrated to zero residual **codes** at each corner. The line needs a coarse survey and replay. TX uses a differential reference. The historic idealized zero missing codes in 10,000 trials does not transfer to this raw chain. For example the SS rising sector boundary is 544.671 − 7 × 108.859 = −217.342 ps. A 256-code enumeration using the differential formula floor(code/8) × coarse + (code mod 8) × fine found all 31 sector boundaries reversed at TT falling and SS rising and falling. Neither FF polarity reversed internally, but code 255 exceeded the reference period by 1.005 and 1.029 ns respectively. TT rising reached 16,420.974 ps with 245.726 ps remaining to wrap. A true monotone 256-code transfer needs further physical interpolation or a different actuator. The ring reset settled to 0x555 without further transitions. Each corner checked 40 snapshot pairs, eight nearest and 32 delta-sigma commands, event deskew, startup, shutdown and one forced outlier via the nominal-count setting. The initial counter reset produced unknown snapshots when enable was low at startup. Both half-turn counters now reset directly on rst_n. Named generate blocks, explicit index sizing and normalized input signals resolved lint issues. UNOPTFLAT is scoped only to the deliberate ring feedback vector.

[Placement and interface plan](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/experimental/macro_placement_plan.md). Tcl command stubs checked the SDC selectors against actual synthesized cell names. OpenSTA and OpenROAD did not run on these islands. Verify resizer preservation, physical asymmetry, launch gating, CDC, reset release, snapshot coherency and extracted oscillation before integration. A half-turn count outside nominal ±1 is a quality flag, not a calibrated droop or temperature reading. At nine nominal counts, a 1.5% rate change is only about 0.14 count. No noisy probe samples were dropped from the reported curve data.

## 7 · Final core and review decision

The 8×4 Tiny Tapeout metadata names Marwan Elgoghel and specifies 60 MHz. The final core has 9,910 generic logic cells including 2,481 flops and four 512×32 macro instances. Each macro has 155 non-clock input bits. Yosys JSON shows 44 registered and 111 constant bits per macro. Violations were zero. The TT standard-cell mapping used Yosys dfflibmap and ABC with the pinned 1.20 V, 25 °C library. ABC reported a merged-SCL conversion warning and used the Liberty format. Physical-only cells, CTS, tap buffers, routing, local timing islands and placement loss are excluded.

| Resource | Area (µm²) |
|---|---:|
| Die | 1,225,257.0624 |
| Four SRAMs, 8 KiB | 318,879.5904 |
| Mapped logic estimate | 227,338.6500 |
| Sum | 546,218.2404 |
| Raw area fraction | **44.5799%** |

The four-SRAM placement is a preflight. Four-lane STA, DRC, LVS, antenna, PDN, precheck and post-route simulation remain unverified. Clock period and gate simulation schedules specify a target, not a silicon speed measurement. The dual-SRAM slack cannot be applied to the larger core. The tests use functional macro models and generic gates without SDF.

### Recommended next experiment

Prioritize deterministic prefixes and state coverage after reviewing the new placement. With seed 1 and feedback B400 the complete 65,535-step sequence contains 65,535 different cyclic 24-bit windows out of 16,777,216 possibilities. The longest zero run is 15. Seed rotation cannot reach a missing header. A prefix followed by a random suffix is a useful directed-random test. For a formal W-method claim also construct the access cover, finite depth bound and distinguishing suffixes. A 32-bit state map shows visited states, not all transitions.

Next consider the 8-bit fine-offset control once a monotone actuator exists. Then consider an idle SRAM recorder with explicit ownership, registered write inputs and a separate authorized capture invariant. A 512-sample trace with 64 post-trigger samples holds 447 pre-trigger samples and the trigger itself. The current top has no picosecond phase source. The codec and post-freeze external decoder, blind challenge and browser arena proposals remain future work. No future publication or scheduled action was authorized or performed.

### Next cloud run, only on explicit release

Review the local diff first. The GDS workflow accepts any push, so an approved trial branch could run before merging. The requested fast-forward path below changes cmos5l and publishes the branch contents. **No release command was executed.** Run only after owner approval, with no uncommitted files and the checkpoint unchanged.

```powershell
if (git status --porcelain) { throw "Review uncommitted changes" }
git switch cmos5l
if ($LASTEXITCODE -ne 0) { throw "Switch failed" }
if ((git rev-parse HEAD) -ne (git rev-parse 'gate1c-checkpoint^{}')) { throw "Review changed baseline" }
git merge --ff-only slice5-overnight
if ($LASTEXITCODE -ne 0) { throw "Merge failed" }
git push origin cmos5l
if ($LASTEXITCODE -ne 0) { throw "Push failed" }
gh run list --repo Elgoghel/tt-protocol-emulator --commit (git rev-parse HEAD)
```

Inspect all three load reports, buffer locations, SRAM M4 pin contacts and new Magic markers even if the workflow is green. Do not lower physical thresholds to obtain a passing badge.

## Reproduction and exact summaries

Use an OSS CAD Suite shell with Python, NumPy, pytest and the project root as the current directory. LIB5 below denotes the directory containing all three pinned Liberty files. The Windows Verilator binary is verilator_bin.exe. Yosys expanded array registers into flops. A Windows lock message referred to a temporary ABC output.blif file on the first final run. A second standalone synthesis produced byte-identical JSON and Verilog without that message.

All 32 final verification commands exited 0. The list below includes the core reproduction commands. Separate diagnostic runs checked both archived GDS files. Earlier failed development attempts and their causes are recorded above. The local evidence bundle contains per-command transcripts including warnings, raw simulation summaries, three-corner check reports, fault tables, proof logs, the generic netlist and a Git patch.

```text
python -m verification.synthesis
verilator_bin.exe --lint-only -Wall --top-module tt_um_transducer_top src/rtl/tt_um_transducer_top.v src/tt_lane.v src/tt_period_estimator.v src/sram_bb.v
python -m pytest -q sim
python -m sim.test_slice3_reprog
python -m sim.test_slice3_reprog build/core.v
python -m sim.test_slice4_lstar
python -m sim.test_slice4_lstar build/core.v
python -m sim.test_slice5_ltimed
python -m sim.test_slice5_ltimed build/core.v
python -m verification.xray_report
python -m sim.test_4lane_concurrent
python -m sim.test_4lane_concurrent build/core.v
python -m sim.test_period_estimator
python -m sim.test_slice5a_zerobubble
python -m sim.test_timed_spacing
python -m verification.check_4sram_floorplan
python -m verification.mutate_rtl
python -m sim.test_subcycle_macros_corner "$LIB5"
python -m verification.mapped_area "$LIB5/sg13cmos5l_stdcell_typ_1p20V_25C.lib"
git diff --check
```

From formal/ the following also exited 0.

```text
sby -f -d ../build/lane-prove lane_formal.sby prove
sby -f -d ../build/lane-cover lane_formal.sby cover
sby -f -d ../build/period-prove period_formal.sby prove
sby -f -d ../build/period-cover period_formal.sby cover
sby -f -d ../build/top-prove top_formal.sby prove
sby -f -d ../build/top-cover top_formal.sby cover
sby -f -d ../build/lane-quick lane_formal.sby quick
sby -f -d ../build/period-quick period_formal.sby quick
sby -f -d ../build/top-quick top_formal.sby quick
```

| Configuration | Proof depth | Cover depth | Reached | Quick BMC |
|---|---:|---:|---:|---:|
| Lane | 7 | 16 | 8/8 | 5 |
| Top | 6 | 28 | 5/5 | 10 |
| Estimator | 5 | 36 | 3/3 | 5 |

Selected stdout from final commands follows. Identical RTL/netlist replay lines appear once.

```text
55 passed in 161.78s (0:02:41)
PASS single run: rows=238590 SPI frames=500
peer=0 MQ=215 EQ=3 EQ_trials=[1, 1, 321] states=8 SRAM=18/512 holdout=500 symbols=32222 mismatches=0
peer=1 MQ=264 EQ=3 EQ_trials=[32, 11, 321] states=8 SRAM=18/512 holdout=500 symbols=32377 mismatches=0
peer=0 product_pairs=8 transitions=16 equivalent=yes minimal=8
peer=1 product_pairs=10 transitions=20 equivalent=yes minimal=8
PASS pin rows=26329
concurrent UART TX/RX + full duplex SPI frames=64 errors=0
EQ seed=a713 steps=257 witness=00000000 trace_equal=yes
EQ seed=a713 steps=93 witness=005d0780 trace_equal=yes
PASS period clocks=   11664125 mismatch=0
rates=64 range=6..6250 lock=64/64 idle=64/64
paired guard rows=48 matched probes=816 shots=9792 bracket checks PASS
Killed 45/45 (100.00%).
generic logic=9910 FF=2481 SRAM=4
TT Liberty mapped logic=227338.6500 um^2 with macros=546218.2404 um^2 die=44.5799%
```
