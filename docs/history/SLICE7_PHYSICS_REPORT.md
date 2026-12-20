# Slice 7 • Routed delay-line characterization

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

**Hold promotion.** Both cloud iterations have been used. The four-bank 60 MHz baseline at b80f3df remains the release candidate. The experimental layout reached extraction with zero reversals but failed slow setup, fast calibration and all-corner deskew accuracy.

## Release record

- [Slice 6D passing layout](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50219044142) used 3c3fa2de. The source, model, test, manifest and workflow parity check against b80f3df returned 0. The fast-forward and annotated tag push were atomic. The evidence commit carried a CI skip. The published OAS hash matched that run's Pages artifact, e9abe63f46320792ad43a21cbd486668a0e3c888fc4a8a97a12aae7682c0317c. The original viewer redirects to the OAS model. Signal Lab remains offline. GitHub denied the feature-branch deployment. The environment retains exactly one branch rule for cmos5l. No exception, retry, WASM build or promotion of the experiment.
- [Run 1](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50238947378), bddc451, stopped at OpenROAD.RepairDesignPostGPL. The cal_source feed spanned 547.705 µm in Manhattan placement distance and the destination was protected. The log reads `[RSZ-3006] Failed to insert buffer before loads for net subcycle.cal_source`. A separate repairable buf_8 now feeds the protected replica. No STA checks were relaxed between runs.
- [Run 2](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50240848089), 3cb00fdcac36c55db95dfef3a02c5755c23addd5, finished routing and extraction. Test and Docs passed. LibreLane rejected the GDS for slow setup. Precheck and hosted GL were skipped. No Slice 7 submission archive was issued. All physical results here use the final files inside the failed run's GDS_logs.zip.

## Physical results

| Corner | Signed setup worst ns | Setup TNS ns | Hold worst ns | Hold TNS ns | Setup / hold violations |
|---|---:|---:|---:|---:|---:|
| FF | +3.304248524 | 0 | +0.155345241 | 0 | 0 / 0 |
| TT | +2.638998428 | 0 | +0.313709956 | 0 | 0 / 0 |
| SS | −1.609233681 | −8.963976481 | +0.574930564 | 0 | 11 / 0 |

Non-fill occupancy is 68.64576% of die and 69.6163% of core. VPWR and VGND worst IR drops are 0.347 and 0.254 mV. Routing DRC, KLayout DRC, Netgen LVS, illegal overlaps, antenna nets and pins, power grid, max capacitance, fanout and slew all report zero. Magic reports 17 DEF/LEF markers. The diagnostic initially rejected a previously unseen M2.e location. Independent inspection found three polygons and zero pairs below 240 nm within the expanded box. After pinning that GDS digest, box and shape count, the audit reconciled all 17 without changing a deck, the GDS or raw counts.

GDS SHA-256 `88cfa229ee80c7946760ca6d02be546802c96bb70ce798d9f3504f66c6676202`

Netlist SHA-256 `35260ee645fc751cd1d068d5078673c6a495abe83d6631a267e6d91bc7c5ead1`

### Failing SS endpoints

| From | To | Slack ns | Cell arcs | Logic | Instances |
|---|---|---:|---:|---:|---|
| ui_in[2] | reply[7] | -1.609234 | 53 | 9 | ui_in[2] -> _34233_ |
| ui_in[2] | reply[1] | -1.288965 | 53 | 10 | ui_in[2] -> _34227_ |
| ui_in[2] | reply[5] | -1.146530 | 51 | 8 | ui_in[2] -> _34231_ |
| ui_in[2] | reply[0] | -1.130788 | 53 | 11 | ui_in[2] -> _34226_ |
| ui_in[2] | reply[3] | -1.117703 | 52 | 10 | ui_in[2] -> _34229_ |
| ui_in[2] | reply[4] | -1.115268 | 51 | 8 | ui_in[2] -> _34230_ |
| ui_in[2] | reply[2] | -0.869868 | 53 | 11 | ui_in[2] -> _34228_ |
| trace_mode[0] | counters[56] | -0.404683 | 43 | 20 | _34341_ -> _34135_ |
| trace_mode[0] | counters[63] | -0.192854 | 43 | 20 | _34341_ -> _34142_ |
| trace_mode[0] | counters[61] | -0.044409 | 43 | 20 | _34341_ -> _34140_ |
| trace_mode[0] | counters[54] | -0.043675 | 42 | 19 | _34341_ -> _34133_ |

The two groups are the host reply decode and trace-mode-dependent counters. The longest path has 53 combinational cell arcs including buffers, with nine logic gates. No failing path terminates in the chain. The extracted constraints contain one false path through 112 replica thermometer nets. TX, register-to-register and SRAM paths remain timed. See [the implementation notes](SUBCYCLE_CONSTRAINTS.md).

## Routed physics

Yosys retained 32/32 TX and 112/112 replica buf_1 stages and 31/31 mux2_1 cells. The physical audit matched each instance and cell type in Verilog and DEF against its transformed GDS reference origin. It traced the SDF data arcs from the first buffer input through each selected five-level mux path. Code 0 contains one buffer. Cell-origin spans and total routed wire lengths per output net are in µm.

| Group | X span | Y span | Mean length | Maximum |
|---|---:|---:|---:|---:|
| TX | 41.76 | 45.36 | 8.617 | 17.040 |
| Mux | 39.36 | 41.58 | 8.805 | 25.020 |
| Replica | 687.36 | 325.08 | 28.013 | 438.300 |

The TX chain is compact. The replica spreads across a large portion of the die. The longest replica net is sc_ref_18. The following table uses FF minimum, TT typical and SS maximum SDF fields. Step is endpoint span divided by 31. DNL is maximum absolute deviation of adjacent steps from that mean. INL is maximum absolute deviation from the endpoint line.

| Corner | Edge | Reversals / ties | Mean ps | Min ps | DNL ps | INL ps | Range ns |
|---|---|---:|---:|---:|---:|---:|---:|
| FF | rise | 0 / 0 | 47.871 | 36 | 11.871 | 22.677 | 1.484 |
| FF | fall | 0 / 0 | 46.581 | 35 | 11.581 | 21.032 | 1.444 |
| TT | rise | 0 / 0 | 73.935 | 59 | 16.065 | 34.774 | 2.292 |
| TT | fall | 0 / 0 | 71.323 | 53 | 18.323 | 31.129 | 2.211 |
| SS | rise | 0 / 0 | 121.968 | 90 | 31.968 | 57.387 | 3.781 |
| SS | fall | 0 / 0 | 116.677 | 88 | 28.677 | 50.871 | 3.617 |

All 186 adjacent differences are strictly positive. Neither SS mean is below 100 ps. These are deterministic extracted values, without statistical mismatch, board parasitics or silicon measurements.

### Cumulative delays in ps through the mux

| Code | FF ↑ | FF ↓ | TT ↑ | TT ↓ | SS ↑ | SS ↓ |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 343 | 405 | 546 | 638 | 893 | 1029 |
| 1 | 391 | 451 | 616 | 708 | 1012 | 1144 |
| 2 | 435 | 494 | 685 | 774 | 1128 | 1252 |
| 3 | 490 | 547 | 768 | 855 | 1270 | 1384 |
| 4 | 544 | 600 | 858 | 936 | 1409 | 1518 |
| 5 | 592 | 646 | 928 | 1007 | 1530 | 1633 |
| 6 | 646 | 699 | 1012 | 1088 | 1667 | 1764 |
| 7 | 693 | 744 | 1082 | 1158 | 1786 | 1878 |
| 8 | 742 | 792 | 1163 | 1231 | 1911 | 2000 |
| 9 | 790 | 839 | 1235 | 1302 | 2035 | 2118 |
| 10 | 843 | 890 | 1317 | 1380 | 2166 | 2244 |
| 11 | 891 | 936 | 1387 | 1451 | 2287 | 2360 |
| 12 | 940 | 985 | 1468 | 1525 | 2414 | 2480 |
| 13 | 988 | 1031 | 1538 | 1596 | 2535 | 2596 |
| 14 | 1034 | 1076 | 1610 | 1664 | 2651 | 2707 |
| 15 | 1081 | 1122 | 1680 | 1734 | 2771 | 2822 |
| 16 | 1125 | 1165 | 1762 | 1802 | 2888 | 2932 |
| 17 | 1172 | 1211 | 1831 | 1872 | 3007 | 3047 |
| 18 | 1216 | 1255 | 1899 | 1939 | 3120 | 3156 |
| 19 | 1265 | 1301 | 1971 | 2010 | 3243 | 3273 |
| 20 | 1301 | 1336 | 2030 | 2063 | 3333 | 3361 |
| 21 | 1348 | 1381 | 2099 | 2133 | 3451 | 3473 |
| 22 | 1396 | 1428 | 2173 | 2204 | 3573 | 3591 |
| 23 | 1449 | 1479 | 2251 | 2282 | 3707 | 3717 |
| 24 | 1496 | 1527 | 2333 | 2355 | 3832 | 3836 |
| 25 | 1542 | 1571 | 2400 | 2423 | 3946 | 3947 |
| 26 | 1591 | 1618 | 2476 | 2496 | 4073 | 4067 |
| 27 | 1639 | 1664 | 2548 | 2568 | 4196 | 4185 |
| 28 | 1692 | 1718 | 2637 | 2647 | 4333 | 4316 |
| 29 | 1737 | 1761 | 2702 | 2714 | 4448 | 4426 |
| 30 | 1785 | 1808 | 2778 | 2785 | 4570 | 4542 |
| 31 | 1827 | 1849 | 2838 | 2849 | 4674 | 4646 |

## Timed CSR and target replay

With the original falling-edge host stimulus, FF and TT completed the full sweep. SS failed at row 265 reading status 0x02 with expected low bits 0x03. The archived SDC gives 3.3332 ns input and output allowances. A second test kept the 16.666 ns clock and drove the next input at +3.334 ns, sampling the corresponding output at +13.332 ns after its capture clock. This provides more setup than changing inputs halfway through the cycle. All corners recovered 137 ps setup and 83 ps hold across 64 edges each. These are parameters of a behavioral target in Verilog, separate from this chip’s STA. At all 192 pad arrivals, relative delays matched the independent SDF mux-path calculation to 0 ps on the integer grid. Adjacent codes bracket a decision threshold. They cannot resolve an arbitrary time within that bracket without the phase scan. The replay explicitly distinguishes the FF calibration range error from a successful scan.

The benchmark programs offset CSR 32 and state match CSR 33 through real host pins, retires actual CAM transitions, reads the selected tap while high, and exercises 32 codes plus corrected maximum and bypass. The receiver uses the simulated pad waveform, a 1 ps phase grid and a behavioral setup/hold acceptance window. Recovering the receiver parameters on that grid does not confer 1 ps actuator resolution. See test/hidden_window.v. SDF instance identifiers are escaped in the source files and renamed consistently for Icarus. Its compatibility path merges conditional delays and uses explicit sink and SRAM delays. It does not enforce timing checks. STA remains authoritative.

## Calibration and deskew

| Corner | Status | CSR 44 | 2 × isolated half-count | Equivalent TX steps/clock ↑ | CSR 45 | Corrected code | Residual ↑ / ↓ ps |
|---|---|---:|---:|---:|---:|---:|---:|
| FF | range error | 0 | ≥224 (saturated) | 348.14 | 0 | 31 | +1800 / +1800 |
| TT | valid | 164 | 190 | 225.41 | 53 | 0 | -492 / -411 |
| SS | valid | 84 | 114 | 136.64 | 39 | 0 | -1981 / -1817 |

A replica count is an estimate. The isolated replica column doubles the number of completed stages at 8,333 ps from the first buffer input. The live CSR also includes launch, tap loading, sampler routing and capture timing. The 112-stage line cannot span the FF half-period. There is no measured full-clock span in this short line. For comparison the report provides a linear equivalent of 16,666 ps divided by average TX step. The signed residual at maximum request is 1,800 ps plus the corrected pad delay minus the uncorrected code 31 pad delay. Negative residual is overcorrection. This is a modeled external delay. Neither pad direction can be separated from a single loop measurement.

## Digital checks

61 pytest tests, 259,072 lockstep cycles, 4,096 extra TX-model cycles, 8/8 Bitwuzla proof/cover jobs, 106/106 mutants killed, Verilator lint and four SRAM registered-input checks passed before Run 2. Generic Yosys logic grew from 14,745 to 15,575 cells (+830). Formal treats the negative-edge calibration launch as arbitrary for synchronous safety proofs. It proves disabled bypass and preserves the write and non-drive assertions. No analog accuracy claim follows from formal.

The functional routed netlist passed all 16 protocols, eight bursts (6,905,076 clocks), reactive CAM (0/4,096 misses at both spacings versus 4,096/4,096 without CAM), and 14,132 IHP model pin rows. D and E each matched 38,000 unseen symbols and all 512 recorded words. These use zero-delay routed functional simulation in bypass mode. The extracted delay tests exercise the chain separately.

The separate UART and L* timed bypass test ran 5,372 UART and 14,017 L* clocks per corner. The original half-cycle bench passed FF and TT. SS logged 9,100 mismatches starting at row 5,785 in L*. With the SDC host phase described above, all three replays passed 19,389 clocks per corner with zero mismatches and no annotation warnings. This sensitivity to stimulus timing is a practical reason to keep the failure visible.
Clock probes measured 198, 279 and 417 ps. No replay supersedes the negative SS STA result.

No transistor simulation ran. No ngspice executable was found on the accessible Windows PATH or in the checked local tool directories. WSL failed to start because of insufficient system resources. The hosted archive supplied SDF and SPEF, with no ngspice result.

## Next engineering gate

Keep the green tag protected. First reduce the host decode path by predecoding the bank and registering the wide data sources before the final byte selector, and localize trace-mode fanout at the counter enables. Preserve read latency or revise the host contract explicitly. For calibration, constrain replica locality, add fast-corner headroom, and equalize internal and return-path delays before applying a calibrated code-to-time lookup. Reject saturated corrections. The SS step target needs a finer physical element or interpolation. A new cloud iteration requires separate authorization.
