# V2 claim ledger

[README](../../README.md) · [Signoff](SIGNOFF.md) · [Proofs](PROOFS.md) · [Tests](TESTS.md)

Every measured number in the README, the line in this repository that backs it, and where that line came from. Paths inside `GDS_logs.zip` refer to the artifact of [run 51892264762](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/51892264762), whose hash is in [SIGNOFF.md](SIGNOFF.md).

| README claim | Evidence line | Original source |
|---|---|---|
| 60 MHz clock, 16.666 ns | [src/config.json:33](../../src/config.json#L33) | Same file |
| Setup slack +1.281 ns, slow corner | [docs/v2-evidence/SIGNOFF.md:21](../../docs/v2-evidence/SIGNOFF.md#timing) | `GDS_logs.zip` runs/wokwi/61-openroad-stapostpnr/nom_slow_1p08V_125C/ws.max.rpt:5 |
| Hold slack +0.121 ns, fast corner | [docs/v2-evidence/SIGNOFF.md:26](../../docs/v2-evidence/SIGNOFF.md#timing) | `GDS_logs.zip` runs/wokwi/61-openroad-stapostpnr/nom_fast_1p32V_m40C/ws.min.rpt:5 |
| 0 setup violations | [docs/v2-evidence/SIGNOFF.md:47](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:82 |
| 0 hold violations | [docs/v2-evidence/SIGNOFF.md:46](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:79 |
| 3,890 flip-flops | [docs/v2-evidence/SIGNOFF.md:52](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:115 |
| 37,215 cells excluding fill: 76,774 total | [docs/v2-evidence/SIGNOFF.md:36](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:6 |
| 37,215 cells excluding fill: minus 39,559 fill | [docs/v2-evidence/SIGNOFF.md:58](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:213 |
| 4 SRAMs | [docs/v2-evidence/SIGNOFF.md:50](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:97 |
| 8 KiB (4 x 512 x 32 bits) | [src/rtl/tt_um_transducer_top.v:372](../../src/rtl/tt_um_transducer_top.v#L372) | Four instances, `sram0` to `sram3` |
| 0 LEF edits, macro hash | [docs/v2-evidence/SIGNOFF.md:119](../../docs/v2-evidence/SIGNOFF.md#stock-sram-macros) | Expected hash enforced in [the plugin](../../librelane_plugin_sram_pdn.py) |
| 0 GDS edits, macro hash | [docs/v2-evidence/SIGNOFF.md:120](../../docs/v2-evidence/SIGNOFF.md#stock-sram-macros) | Expected hash enforced in [the plugin](../../librelane_plugin_sram_pdn.py) |
| Precheck 10 of 10 | [docs/v2-evidence/SIGNOFF.md:137](../../docs/v2-evidence/SIGNOFF.md#tiny-tapeout-precheck) | `precheck_reports.zip` results.md, ten rows |
| KLayout 0 errors | [docs/v2-evidence/SIGNOFF.md:60](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:241 |
| LVS 0 errors | [docs/v2-evidence/SIGNOFF.md:62](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:246 |
| 7 Magic markers | [docs/v2-evidence/SIGNOFF.md:59](../../docs/v2-evidence/SIGNOFF.md#final-metrics) | `GDS_logs.zip` runs/wokwi/final/metrics.json:240 |
| 0 of 7 Magic markers are real violations | [docs/v2-evidence/SIGNOFF.md:71](../../docs/v2-evidence/SIGNOFF.md#magic-markers) | `python3 docs/v2-evidence/magic_markers.py` |
| Nearest metal 0.275 um, rule needs 0.24 um | [docs/v2-evidence/SIGNOFF.md:87](../../docs/v2-evidence/SIGNOFF.md#magic-markers) | `python3 docs/v2-evidence/magic_markers.py` |
| Hosted gate-level test, 1 of 1 | [docs/v2-evidence/SIGNOFF.md:154](../../docs/v2-evidence/SIGNOFF.md#hosted-gate-level-test) | gl_test job log, run 51892264762 |
| Netlist equals RTL, 3,829 register pairs | [docs/v2-evidence/PROOFS.md:48](../../docs/v2-evidence/PROOFS.md#routed-netlist-equals-the-rtl) | `python -m verification.post_pnr` |
| Equivalence verdict | [docs/v2-evidence/PROOFS.md:55](../../docs/v2-evidence/PROOFS.md#routed-netlist-equals-the-rtl) | `build/base.log`, `build/proof.log` |
| 6 of 6 formal blocks proved | [docs/v2-evidence/PROOFS.md:22](../../docs/v2-evidence/PROOFS.md#property-proofs) | Six `_prove` lines, `sby -f <task>.sby prove` |
| Timing fix changed no cycle | [docs/v2-evidence/PROOFS.md:66](../../docs/v2-evidence/PROOFS.md#the-timing-fix-changed-no-cycle) | `python -m verification.v2_identity` |
| 343 queries, 4 rounds, 14 states | [docs/v2-evidence/TESTS.md:77](../../docs/v2-evidence/TESTS.md#discovering-cloning-and-monitoring-a-switch) | `python -m verification.v2_switch build/routed.v` |
| 28 rules, 0 mismatches against the reference | [docs/v2-evidence/TESTS.md:80](../../docs/v2-evidence/TESTS.md#discovering-cloning-and-monitoring-a-switch) | `python -m verification.v2_switch build/routed.v` |
| 10,000 valid transactions, 0 mismatches | [docs/v2-evidence/TESTS.md:85](../../docs/v2-evidence/TESTS.md#discovering-cloning-and-monitoring-a-switch) | `python -m verification.v2_switch build/routed.v` |
| First wrong reply at clock 643 | [docs/v2-evidence/TESTS.md:79](../../docs/v2-evidence/TESTS.md#discovering-cloning-and-monitoring-a-switch) | `python -m verification.v2_switch build/routed.v` |
| 512-clock recording, 447 before the mismatch | [verification/switch_demo.py:63](../../verification/switch_demo.py#L63) | 512 minus the trigger minus the 64 post-trigger clocks set here |
| 128 of 128 I2C addresses, sigrok | [docs/v2-evidence/TESTS.md:36](../../docs/v2-evidence/TESTS.md#decoding-by-upstream-sigrok) | `python -m verification.v2_decode`, run 51892096695 |
| 128 I2C addresses and 64 SPI sessions, routed | [docs/v2-evidence/TESTS.md:47](../../docs/v2-evidence/TESTS.md#spi-and-i2c-targets-on-the-routed-netlist) | `python -m sim.test_stride build/routed.v` |
| SPI at 10 MHz: 3 clocks per half period | [sim/test_stride.py:127](../../sim/test_stride.py#L127) | 60 MHz / 6 |
| 60 SPI aborts after 0 to 14 edges | [sim/test_stride.py:124](../../sim/test_stride.py#L124) | 4 modes x 15 cut points |
| SPI modes 0 to 3, sigrok | [docs/v2-evidence/TESTS.md:32](../../docs/v2-evidence/TESTS.md#decoding-by-upstream-sigrok) | Four `spi` lines |
| UART 4,800 to 1,000,000 baud, sigrok | [docs/v2-evidence/TESTS.md:18](../../docs/v2-evidence/TESTS.md#decoding-by-upstream-sigrok) | Seven `uart` lines |
| UART glitch, 2% baud and overflow, routed | [docs/v2-evidence/TESTS.md:56](../../docs/v2-evidence/TESTS.md#uart-and-i2c-controller-on-the-routed-netlist) | Seven `compact UART` lines |
| I2C controller, three rates, sigrok | [docs/v2-evidence/TESTS.md:12](../../docs/v2-evidence/TESTS.md#decoding-by-upstream-sigrok) | Six `master` lines, last digit 0 write, 1 read |
| I2C controller, three rates, routed | [docs/v2-evidence/TESTS.md:63](../../docs/v2-evidence/TESTS.md#uart-and-i2c-controller-on-the-routed-netlist) | Six `controller` lines |
| WASM 42,061 clocks, 0 mismatches | [docs/v2-evidence/TESTS.md:122](../../docs/v2-evidence/TESTS.md#webassembly-build) | wasm job log, run 51892096695 |
| 99 of 99 regression tests, about 11 minutes | [docs/v2-evidence/TESTS.md:110](../../docs/v2-evidence/TESTS.md#full-regression-on-rtl) | `python -m pytest -q sim` |
| SRAM rule takes 2 clocks | [src/tt_lane.v:5](../../src/tt_lane.v#L5) | Next line gives retirement at n+2 |
| CAM rule takes effect on the same clock | [src/tt_lane.v:6](../../src/tt_lane.v#L6) | Same file |
| 4 CAM entries | [src/tt_lane.v:213](../../src/tt_lane.v#L213) | Same file |
| Eight-byte FIFOs | [src/tt_lane.v:109](../../src/tt_lane.v#L109) | Same file |
| 512 words per lane: 9-bit table address | [src/tt_lane.v:92](../../src/tt_lane.v#L92) | Lookup key is 9 bits too, line 228 |
| Shadow mode, 32 states: 5-bit state number | [src/tt_lane.v:97](../../src/tt_lane.v#L97) | Same 5 bits enter the witness, line 694 |
| Shadow mode, 32 states: measured | [docs/v2-evidence/TESTS.md:96](../../docs/v2-evidence/TESTS.md#state-limits) | `python3 -m docs.v2-evidence.state_limits`, RTL and routed |
| Clone running alone, 170 states at 3 words each | [docs/v2-evidence/TESTS.md:99](../../docs/v2-evidence/TESTS.md#state-limits) | `python3 -m docs.v2-evidence.state_limits`, RTL and routed |
| Learning stops at 32 states | [docs/v2-evidence/TESTS.md:98](../../docs/v2-evidence/TESTS.md#state-limits) | `python3 -m docs.v2-evidence.state_limits`, RTL and routed |
| Learning comparator looks once per symbol | [src/tt_lane.v:589](../../src/tt_lane.v#L589) | Enabled for lane 1 by the sequence generator, tt_um_transducer_top.v line 556 |
| UIO5 shadow input has no internal synchronizer | [src/rtl/tt_um_transducer_top.v:487](../../src/rtl/tt_um_transducer_top.v#L487) | `pads` is the raw pin, line 9 |
| Gauntlet: 12 passed | [results.json:23](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L23) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: 0 partial | [results.json:24](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L24) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: 0 failed | [results.json:25](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L25) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: 23 eligible decoders | [results.json:7](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L7) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: drand round 35159832 | [results.json:4](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L4) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: per-protocol words, lanes, fields and netlist coverage | [results.json:30](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L30) | `python3 experiments/blind_gauntlet/repro.py`, gauntlet branch |
| Gauntlet: 111 decoders installed, 88 excluded | [GAUNTLET_REPORT.md:100](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/GAUNTLET_REPORT.md?plain=1#L100) | `pool_manifest.json` |
| Gauntlet: 3 programs adjusted after the draw | [GAUNTLET_REPORT.md:88](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/GAUNTLET_REPORT.md?plain=1#L88) | Same section |
| 7-bit CRC in a 256-word lane | [results.json:331](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json#L331) | `words` of `sdcard_sd` |
