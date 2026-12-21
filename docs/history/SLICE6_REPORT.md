# Slice 6 engineering disposition

**Hold fabrication at 60 MHz.** The [last feature build](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50073001570) at 348f123 is the best measured layout. It has 333 failing slow-corner setup endpoints. Precheck, hosted gate-level simulation and viewer were skipped. Docs and RTL Test passed. This is a candidate layout only. Gate 1C stays at acb0dbf.

## Three physical runs

1. [6beea8f](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50024736770) used four stacked SRAMs, the 48% resizer capacitance margin and default DELAY 4 mapping. The completed VPWR/VGND grid had zero violations. Global routing overflow was 28,869, including 24,443 on Metal3 alone. Detailed routing still reported 37,045 intermediate violations after iteration 13. GitHub cancelled iteration 14 without an archive. The job annotation reads `The job has exceeded the maximum execution time of 6h0m0s`. The final log error was `The operation was canceled.`
2. [d44dfbb](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50043488233) used AREA 0, 54% placement density, a 10% global routing capacity adjustment and a 50 ps placement hold margin. Global routing overflow fell to zero. The routed design had 508 slow setup violations, WNS −5.541804 ns and TNS −1172.161580 ns. Maximum reported counts were 21 capacitance, 139 slew, 16 fanout and one antenna net. DEF signal net3210 measured 2,232.125 µm of segments including antenna loads. In the slow report SRAM1 output 24 reached 101.399 fF against 64 fF. The worst path ran from cfg_lfsr_en into lane 2 RX storage. The original Gate 1C offenders had only one sink each, with 459.31 and 286.74 µm of routing. Fanout alone cannot predict the pin load.
3. [348f123](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50073001570) moved the SRAMs toward the perimeter, kept the tile and 16.666 ns clock, and targeted 300/220 µm signal lengths during placement/global-route repair. It set 2 ns setup optimization margins, 70% capacitance margins, 60/70% slew margins and up to five antenna repair passes. No signoff constraint was relaxed. The physical changes eliminated the electrical and antenna violations. The flow exits with `Setup violations found in the following corners: * nom_slow_1p08V_125C`.

| Final extracted corner | Setup worst ns | Setup TNS ns | Hold worst ns | Hold TNS ns |
|---|---:|---:|---:|---:|
| FF 1.32 V −40 °C | 7.252116 | 0 | 0.045093 | 0 |
| TT 1.20 V 25 °C | 4.782505 | 0 | 0.214258 | 0 |
| SS 1.08 V 125 °C | −2.157700 | −301.025872 | 0.492859 | 0 |

The slow path implies approximately 53.12 MHz under this analysis. No lower-frequency signoff was performed. The worst path starts at lane 3 timer[11] (_33260_/Q) and ends at rx_mem[3][5] (_34113_/D). Of 333 listed failures, 195 start at trace_mode, 74 at a lane timer and 64 at emit_sync. 204 end in RX memory, comprising 76 from trace_mode and 64 each from timers and emit_sync. On the single worst path OpenSTA reports 18.024279 ns from Q to D. Its 55 cell arcs account for 17.911785 ns and net increments for 0.112494 ns. Load and slew still influence cell delays. Eliminating the wire increments alone would leave over 2 ns of negative slack. A future revision should register a local lane enable and precompute timer expiry and RX writes while preserving the one-clock CAM contract. Repeat the formal, lockstep and routed checks before accepting such a change. No false paths were added.

* Final KLayout DRC, routing DRC, illegal overlaps, Netgen LVS, antenna, power connectivity, capacitance, slew and fanout violation counts are all zero. Netgen reports a unique match. Worst VPWR drop is 0.254 mV and VGND rise is 0.244 mV. These are standalone tile estimates without integrated package source locations.
* The pre-existing Magic DEF/LEF diagnostic remained enabled. Its raw report has 14 markers. The GDS geometry audit found zero qualifying wide neighbors for one M2.f and twelve M3.f markers. At M2.e (1262.000,491.920)–(1262.020,497.600) µm, the three nearby M2 polygons have no spacing pairs below 240 nm. Build 2 had 19 markers, also checked against its own GDS. These counts remain in the reports.
* Final core utilization is 65.0657%. Non-fill instance area divided by die area is approximately 64.16% from rounded metrics. The initial mapped estimate of 50.6075% excluded clock and repair cells. Final floorplan uses FS at (48.32,26.46) and (1262.24,26.46) µm, N at (48.32,491.40) and (1262.24,491.40) µm.
* GDS SHA-256 is `34447ca68df5bd7e284002dd81f01dbf01ee07568c1c3ab316073d42fbc9af9a`. Functional netlist SHA-256 is `e62654bcda864b29363c90719f16afe5454fdda3bfdb99b1071978ad539af0d9`.

## Reproduction

Use the corresponding GitHub GDS_logs.zip. The first command must fail with exit 1 on the final candidate. The geometry check requires KLayout Python. For local functional replay supply the pinned SG13CMOS5L Liberty directory and the IHP Verilog directory containing sg13cmos5l_udp.v and sg13cmos5l_stdcell.v at e73adb4045731ddec21634146d536380057f6a26. Use the OSS CAD Suite on PATH, set VERILATOR_ROOT, and provide g++.

```text
python -m verification.routed_budget GDS_logs.zip
python docs/audit_sram_markers.py GDS_logs.zip
python -m verification.routed GDS_logs.zip LIB_DIRECTORY VERILOG_DIRECTORY
python -m verification.replay_pins
python -m sim.fastpins build/routed.v
python -m verification.replay_pins build/routed.v
python -m sim.test_protocol_gauntlet build/routed.v
python -m sim.test_slice6_deep_xray build/routed.v
python -c "from sim.test_slice6_upgrades import run,ROOT;run(ROOT/'build/ihp3',ROOT/'build/ihp_routed.v',True)"
```

The full fast replay uses Liberty-derived functional cell models. The Icarus cross-check uses the IHP cell and UDP models. Both are zero-delay tests without SDF. The fast replay checks defined output bits over 1,846,581 recorded pin cycles from Slice 3, L*, timed discovery, concurrency, Slice 6 and spacing. New protocol and discovery tests run directly against the routed binary. A passing functional replay cannot certify the clock period.

## Digital and experimental evidence

The full local suite passed 58 tests. Slice 6 ran 259,072 fuzz clocks, all 256 offsets, 128 randomized magic headers and four complete SRAM dumps. Generic synthesis produced 14,074 logic cells including 3,269 flip-flops plus four SRAMs. Per macro 44 of 155 non-clock inputs come from flops, the remainder are constants. All six proof/cover tasks passed with Bitwuzla, generating 18 cover VCDs. All 100 single mutants were detected, including one SRAM protection error missed by simulation and caught by bounded checking.

The 16 host-assisted protocol runs used 26,650,175 clocks per implementation. Both discovery targets passed 2,000 unseen 19-symbol transactions each. The scorecards matched byte for byte across RTL, Yosys and both completed routed netlists. Both routed netlists also passed 1,846,581 replay clocks and the shorter IHP model check of 14,129 pin rows each. The discovery fixtures model timing in software. D uses three positive snippets and a known CRC convention. Neither protocol compliance nor arbitrary secret recovery is established.

At post depth 64 the 512 words hold 447 earlier samples, the trigger sample and 64 later samples. Prefix and recorder depth controls are shared. The per-lane sweep controls digital commands. The physical tap selection is experimental.

See [host registers](SLICE6_HOST.md), [protocol matrix](PROTOCOL_GAUNTLET.md), [deep discovery](DEEP_XRAY.md), [timing experiments](MONOTONE_TIMING_PROOF.md) and [mutation details](MUTATION_REPORT.md). The timing islands remain isolated. The median flag gave no measurable improvement in the deep benchmark. There is no measured silicon timing result.
