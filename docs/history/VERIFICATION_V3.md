# Verification and limits (V3 archive)

> **Archived. This page describes V3, not the submitted chip.** V3 is commit [`704be7c`](https://github.com/Elgoghel/tt-protocol-emulator/tree/704be7c4e6e6fdb9c7cd73d45d78031918fe0388). For V2 (`60198ea`) read the [README](../../README.md), [architecture](../ARCHITECTURE_V2.md), [programming notes](../V2.md) and [signoff](../v2-evidence/SIGNOFF.md). Do not read any number below as a V2 result. Links to files that changed since V3 point at the V3 commit.

[Lane source](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/compiler/protocols/lanes.py) · [Historical reports](./) · [Frozen hardware manifest](../FROZEN_SILICON_MANIFEST.json) · [Ubuntu workflow](../../.github/workflows/frozen.yaml)

## Default-branch rebuild

[The cmos5l build of 4afff51](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50707033032) passed hardening, all 10 Precheck items and hosted gate-level simulation. Both builds used Tiny Tapeout action revision `715292c32fb10dbb8efe8e4378e66828e6977c05`. The routed netlist is byte-identical to 144c159. Its SHA-256 is `6a763b3b5fdd72c5a50c4720bcedeb08ced18ec5eb97871f6f10e140bad7fd6c`.

| Layout | SHA-256 |
|---|---|
| Original 144c159 | `292651ccdbd981a3d5eddaf8e01e3b68acc28f217755c40e2cbf7e717d4ea08e` |
| Rebuilt 4afff51 | `934bfee1246872cbced3c0ca99b8ec5ebfb40e7bbb656faee1c2572c168e31af` |
| Both with date fields zeroed | `73a8177c1691944efdab431ed72021b54bbab724513b2b1f85be0e8c95e3ecc4` |

Only the dates in 194 GDS library and structure headers changed. The comparison walked each big-endian record by length, zeroed only the 24 date bytes in each 28-byte BGNLIB or BGNSTR record and compared all remaining bytes including padding. The original manifest and quick-check reference remain pinned to 144c159.

All three timing corners matched. The raw Magic report was identical and the same 16 markers reconciled against the rebuilt shapes. All 543 retained cells and 378 positive delay steps matched the original extraction. The two Yosys equivalence proofs passed again for 3,807 paired flip-flops.

**Original protocol limits.** The original I²C controller uses a fixed period and cannot wait for arbitrary target clock stretching. The stretching target was tested with a separate external controller. SPI peers use synchronized starts. The newer edge programs have their own timing and framing contract. See [program assumptions](PROGRAMMING_V3.md).

## Edge-clocked verification

[Timing boundaries and VCDs](../edge/README.md) · [Expected cases](../edge/cases.json) · [Pin proof](../../verification/pin_proof.py)

The source suite builds native Verilator with a C++17 compiler. It includes the two gauntlets, burst playback, reactive CAM and deep recovery scripts. The 42-exercise suite still distinguishes playback from live traffic. The edge test replays the earlier 11 lane cases and checks 21 additional captures. The independent gate job prepares the original frozen netlist, builds a second native model and checks the same captures. Each compares recorded pin values and FIFO results. Digital comparison excludes pad timing.

```sh
python -m verification.pin_proof
python -m pytest -q sim
python verify_submission.py --quick
python -m sim.fastpins build/routed.v
python -m verification.edge_suite --routed
python -m verification.decode_edge
```

The last command requires upstream sigrok-cli on Ubuntu. It checks actual field annotations for both SPI directions, UART and I²C including terminal NACKs. Native C++ builds need Verilator headers. In CI the WASM job runs cmp against the checked-in binary before testing 35,073 native cycles. The verification workflow also listens on cmos5l once promoted. Pages remains manual on that branch.

The proof checks the hash of tt_lane.v, adds assertions to a temporary build copy and runs the lane prove and cover tasks with Bitwuzla. On each retirement it checks the next registered pin state against the command bits for hold, low, high, shift, release, toggle, CRC and open-drain. A cover requires a high drive to occur. The existing freeze checks for RTL, metadata and license remain. The updated datasheet and the original 144c159 version have separate integrity checks.

## Reproduce the checks

Use a full Git checkout. The tested environment uses Python 3.12 with assertions enabled, Node.js, GitHub CLI, and OSS CAD Suite 2026-12-13 on PATH. Icarus Verilog and Yosys are used for the gate smoke test. The two older experimental timing fixtures depend on Icarus delay semantics. Ubuntu's Icarus 12 disagreed with the pinned version. The CI job runs the unmodified timing assertions on the pinned toolchain.

```sh
git -c core.autocrlf=false clone --branch fix/edge-clocked-targets https://github.com/Elgoghel/tt-protocol-emulator.git
cd tt-protocol-emulator
python -m pip install pytest numpy scipy pyyaml
python -m verification.lanes
python verify_submission.py --quick
python -m pytest -q sim
```

The lane command needs no downloaded layout. Quick verification additionally needs authenticated `gh` to download the [original submission artifact](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) while available, or a local copy of that artifact at `build/tt_submission.zip`. The typical corner timing library is downloaded and hash checked on first use. Network time varies.

- **Live on every quick run.** The [pin driver](../../sim/lane_bus.py) executes all eleven new lane cases on packaged Verilator-WebAssembly, including dynamic ACK decisions, FIFO readback and comparisons against separate runs. It compares regenerated waveform files with the routed captures. Icarus exercises 348 pin rows on the gate model. Node tests 1,000 software machines.
- **Evidence checks.** Quick verifies hardware hashes, 543 preserved structures, the 10 recorded precheck results, waveforms and prior formal logs. It does not rerun routing or the formal solvers. CI separately builds the frozen Verilog into WebAssembly, compares 35,073 cycles with native Verilator, and runs the entire pytest suite.
- **Independent field decoding.** On Ubuntu install sigrok-cli and libsigrokdecode4, then run `python verification/decode_lanes.py`. It samples each committed VCD at 60 MHz and checks UART starts, stops and bytes, SPI transfers in both directions, and I²C addresses, data and ACK/NACK decisions. The [19 transcripts](../lanes/sigrok/) include commands and exit codes. MISO is presented as a separate data line to the SPI decoder. No replacement bytes are supplied.

To regenerate the routed evidence after quick preparation, set VERILATOR_ROOT to the installed Verilator data directory and have a C++17 compiler available. These commands compare without overwriting committed traces.

```sh
python -m sim.fastpins build/routed.v
python -m verification.lanes build/routed.v
```

The [full replay requirements](FINAL_MARATHON_REPORT.md) include the full route archive and macro LEF. The [later verification record](PHASE6.md) supersedes earlier tool availability notes.

## What passed on silicon revision 144c159

The [Tiny Tapeout run](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) belongs to the frozen hardware commit. No physical device has been measured.

| Check | Result |
|---|---|
| [Static timing](../signoff8/budget.log), 60 MHz | Slow setup +279.726 ps, fast hold +142.407 ps, zero violations at all three corners |
| [Physical checks](../signoff8/budget.log) | Zero routing and KLayout rule errors, illegal overlaps, Netgen layout/schematic mismatches or grid violations |
| [Precheck](../signoff8/precheck.md) and hosted gate simulation | 10/10 and pass |
| [Yosys SAT equivalence](POST_PNR_LEC.md) | Reset and transition obligations for 3,807 paired flip-flops under a shared initial-state model |
| [Mutation tests](MUTATION_REPORT.md) | 131/131 intentional changes detected |

## Deviations from stock flow & full transparency

**SRAM abstract.** A LEF is an abstract map of pins and blocked areas. GDS encodes the fabricated shapes. The [hardening plugin](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/librelane_plugin_sram_pdn.py#L71-L89) checks the original macro file hashes and writes a run-local LEF. [The correction](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/sram_abstract.py) splits 32 Metal4 obstruction rectangles at aligned VDD! and VDDARRAY! columns. It leaves the pin rectangles, PDK installation and original macro GDS intact. A stripe extension step adds physical metal. The plugin checks the completed grid and handles an escaping issue in Netgen's supply-name JSON.

**What the geometry establishes.** The [audit](../../verification/layout_evidence.py) reads the submitted GDS and final placement and routing file (DEF). [Its output](../lanes/layout.txt) shows 32 empty gaps with Metal4 ends and 240 nm side clearance in the source macro. Each placed SRAM uses 17 bridges. All 57 VPWR and 57 VGND stripes were found in top-level Metal4. No stripe overlapped the opposite rail's macro pins. After subtracting those stripes, no top-level Metal4 remained in the four interiors inset by 0.5 µm. The [signal-route check](../../verification/check_sram_m4.py) independently counted zero interior signal segments and reported zero VGND shorts there. This comparison does not by itself establish electrical connectivity. Netgen, grid checks and the [voltage-drop report](../signoff8/budget.log) are separate evidence.

**Magic.** The abstract DEF/LEF design-rule check ran with fatal handling disabled. Some markers extend outside the nominal macro boundary. The [read-only comparison](../audit_sram_markers.py) checked the actual geometry at [all 16 locations](../signoff8/audit.log). Two M2.e locations had no offending spacing pairs. Three M2.f and eleven M3.f locations had no triggering wide neighbors. The separate Magic illegal-overlap and physical KLayout checks remained mandatory. The [competition FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq) warns about LEF-only power fixes and discusses internal SRAM markers. It does not explicitly approve this project's deviations. Organizer acceptance remains open.

**Cell count.** The final DEF has 78,742 placed instances. Excluding 20,017 fillers and 20,349 decoupling cells leaves 38,376 instances including four SRAMs. The [breakdown](../lanes/layout.txt) separates logic, registers, delays, drive and physical support. The 71.30% non-fill die area includes the macros. It is not a logic utilization claim. The four unused experimental HDL modules are `tt_chain_ring.v`, `tt_sector_clamp.v`, `tt_subcycle_32x8_macro.v` and `tt_subcycle_ring11_macro.v`. Their directory also contains two support files. None appears in [info.yaml](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/info.yaml).

For the geometry check provide the original tt_submission.zip and GDS_logs.zip from the frozen run, and macro.lef and macro.gds for RM_IHPSG13_1P_512x32_c2_bm_bist at IHP-Open-PDK revision `e73adb4045731ddec21634146d536380057f6a26` in build. The scripts reject mismatched macro hashes.

```sh
python -m pip install klayout==0.30.14
python -m verification.layout_evidence
python docs/audit_sram_markers.py build/GDS_logs.zip
```

## Threshold switch evidence

[Reference](../../sim/threshold_switch.py) · [Recovered HDL](../judge/recovered_switch.v) · [Measured results](../judge/balanced.json) · [Recording guide](../demo-video-kit/README.md)

The [checker](../../verification/switch_equivalence.py) parses the actual Verilog reset and case rules and explores every reachable reference/HDL pair on both input bits. The reference retains two distinct error configurations and two write configurations that the HDL can merge. The 16 reachable pairs give 32 edges and cover all 28 HDL rules in 14 learned states with zero mismatches. This establishes **synchronous symbol-level equivalence from reset**. It says nothing about physical timing, analog behavior or complete ASIC signoff.

```sh
python -m verification.switch_equivalence
python -m pytest -q sim/test_phase8.py
python -m verification.switch_holdout --routed
python -m verification.continuous_spi --routed
python verification/reactive_decode.py
python -m verification.markdown_links
```

The first two commands require no gate build. Build the routed model above before using --routed. Decoding requires Ubuntu sigrok-cli. Quick verification also runs the product check, compiled switch discovery, the original 2,000-word replay, streaming SPI, native digest comparison and internal link checks. Full pytest adds the structured workload and a mutation test. The quick archive check retains the original 144c159 hashes.

**Two different distributions.** In the original 2,000 distinct random words, 52,800 / 62,000 bits began in the absorbing error state. Both models agreed but this mostly tested a stuck reply. In the [structured suite](../../verification/switch_holdout.py), seed 80719 produces 10,000 distinct valid words with 5,000 first writes at each gain. After unlocking, each reads the setting back and converts twice without resetting. Random reads, conversions and write/read pairs follow. The 350 additional malformed words enter the error state, take both error loops and are each followed by a fresh reset and successful unlock. Recovery requires reset.

The programmed emulator and Icarus simulation of the recovered HDL each matched every reference reply across 464,747 valid and 3,928 malformed symbols. Coverage is balanced by first register value. Rule frequencies are intentionally unequal because legal paths cannot exercise error-only rules.

| HDL key | State | Input | Valid hits | Malformed hits |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 14,930 | 1,128 |
| 1 | 0 | 1 | 10,000 | 350 |
| 2 | 1 | 0 | 10,000 | 293 |
| 3 | 1 | 1 | 0 | 57 |
| 4 | 2 | 0 | 0 | 31 |
| 5 | 2 | 1 | 10,000 | 262 |
| 6 | 3 | 0 | 0 | 53 |
| 7 | 3 | 1 | 10,000 | 209 |
| 8 | 4 | 0 | 65,244 | 102 |
| 9 | 4 | 1 | 20,080 | 107 |
| 10 | 5 | 0 | 20,080 | 65 |
| 11 | 5 | 1 | 0 | 42 |
| 12 | 6 | 0 | 35,279 | 0 |
| 13 | 6 | 1 | 29,965 | 102 |
| 14 | 7 | 0 | 25,044 | 0 |
| 15 | 7 | 1 | 24,909 | 102 |
| 16 | 8 | 0 | 0 | 350 |
| 17 | 8 | 1 | 0 | 350 |
| 18 | 9 | 0 | 0 | 65 |
| 19 | 9 | 1 | 20,080 | 0 |
| 20 | 10 | 0 | 54,751 | 0 |
| 21 | 10 | 1 | 19,878 | 102 |
| 22 | 11 | 0 | 34,763 | 0 |
| 23 | 11 | 1 | 19,988 | 0 |
| 24 | 12 | 0 | 19,878 | 56 |
| 25 | 12 | 1 | 0 | 46 |
| 26 | 13 | 0 | 0 | 56 |
| 27 | 13 | 1 | 19,878 | 0 |

**Independent faults.** Each test runs a healthy control, changes one reply condition, checks the first failure against the predicted sample cycle and reads back all 512 words. The passive lane never drives the reply. For clock 643 the recorder word is 01042083, whose bit 13 flags lane 1. The witness is a separate register.

| Fault | State | Clock | Witness | Recorder |
|---|---:|---:|---|---|
| High-gain conversion | 13 | 643 | 02836f80 | [01042083](../judge/conversion.csv) |
| High-gain read | 11 | 627 | 02735f80 | [000c2073](../judge/read.csv) |
| Write acknowledgement | 7 | 595 | 02533f80 | [020c2053](../judge/write.csv) |

**Continuous SPI.** [The target](../../verification/continuous_spi.py) uses one GO and no host commands across 46,084 clocks. It reacts to 128 random mode-1 bytes, with 33 zero-gap boundaries. An external controller changes MOSI on rising edges. The high nibble determines whether the low reply nibble is F (odd parity) or 0 (even). The first four reply bits are zero. The [VCD](../judge/continuous.vcd) contains only SCLK, MOSI and MISO. [Input vectors](../judge/continuous.json) give start clock, extra idle clocks, half-period, command and reply. Half-periods are 16, 20 or 24 clocks. The test checks the falling sample and two clocks on each side. SCLK starts low. After synchronization the first edge establishes phase. A missing or extra edge can lose alignment. There is no CS gating, abort recovery or general asynchronous timing guarantee. This is distinct from the synchronized four-mode tests.

## Public randomness and timing limits

The public drand beacon supplied randomness for two sets of five simulated machines. [Round 34,973,207](RECOVERY.md) followed layout freeze and preceded the generator commit. [Round 34,998,183](CHALLENGE2.md) followed that commit by 71,002 seconds. Each challenge produced zero mismatches in 10,000 transactions. Neither was independently administered.

The [paired cumulative distribution fit](METROLOGY.md) is simulation-only. It reached 6.201 ps worst 95th-percentile error with 1,024 shots per threshold per tap, shared paths and known jitter. Raw loopback residual reached +243 ps. The roughly 10 ns pad and mux round trip still limits external response. The statistical estimate does not establish single-shot precision.

## AI use

AI coding agents helped implement the RTL, compiler, fixtures, physical fixes, test programs and documentation. Shared assumptions can affect both implementations and tests. The public pin traces, external decoders, separate equivalence checks and physical reports allow independent review. History includes [the original coverage matrix](SIGROK_VERIFICATION.md) and [device-recovery experiments](RECOVERY.md).
