# Slice 6B · Four-bank engineering report

**Hold fabrication.** Two 60 MHz setup endpoints and six hold endpoints remain on [c913ebf](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50156479038). Precheck and hosted gate-level simulation were skipped in both runs. There is no Precheck score. Docs and Test passed twice. Both cloud iterations are exhausted. No signoff constraint changed. The protected branch and checkpoint remain at acb0dbf.

## Physical progression

| Revision | Setup failures | SS worst ns | SS total negative ns | FF hold failures | FF worst hold ns |
|---|---:|---:|---:|---:|---:|
| Slice 6 baseline 348f123 | 333 | −2.157700 | −301.025872 | 0 | 0.045093 |
| [Run 1 f40f622](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50134545473) | 158 | −1.280927 | −83.814352 | 0 | 0.051583 |
| Run 2 c913ebf | 2 | −0.422574 | −0.620725 | 6 | −0.081506 |

| Run 2 extracted corner | Setup worst ns | Hold worst ns | Setup TNS ns | Hold TNS ns |
|---|---:|---:|---:|---:|
| FF 1.32 V −40 °C | 7.467473 | −0.081506 | 0 | −0.411914 |
| TT 1.20 V 25 °C | 5.301010 | 0.063602 | 0 | 0 |
| SS 1.08 V 125 °C | −0.422574 | 0.343513 | −0.620725 | 0 |

The original 20 worst paths all ended in RX memory. A local GO/STOP register, registered timer flags, speculative EXT_SYNC key and an RX commit register with forwarding removed every failing memory endpoint. The first revision still crossed from trace mode through the lane 0 output mux, lane 1 CAM and discrepancy detector back to lane 0. Its 56-arc critical path ended at rx_count[3]. The second revision precomputes the same-cycle fault for both possible pin levels. A formal assertion proves that the selected result equals mismatch on retirement. Local Icarus first exposed stale values from implicit function dependencies. Passing every dependency explicitly fixed the replay. Top induction also needed the four lane-run invariants, now asserted and proved.

Worst setup slack improved 1.735126 ns overall. The new worst path is different. Neither the requested 3.5 ns reduction nor +0.50 ns margin has been demonstrated. The latest Q-to-D delay is 16.243597 ns across 47 cell arcs, with 0.128422 ns of reported net increments. The unchanged 16.666 ns constraint still fails. Reducing frequency would not fix fast hold.

Both revisions have zero KLayout DRC, routing DRC, illegal overlap, Netgen LVS, antenna, max-capacitance, fanout, slew and power-grid violations. Each has 13 Magic abstract-layout markers. Both independent GDS audits found no qualifying wide neighbors. Preserve those raw counts. Final standalone VPWR drop is 0.257 mV and VGND rise is 0.208 mV. Final non-fill die occupancy is 65.5850% and core utilization 66.5123%. The earlier run measured 0.317/0.452 mV and 65.3181%/66.2417%.

## Eight remaining endpoints

```text
[hold reg-reg] _33272_/Q -> sram0/A_REN : -0.081506 \ren[0] sram0
[hold reg-reg] _33274_/Q -> sram0/A_MEN : -0.076397 \men[0] sram0
[hold reg-reg] _33474_/Q -> sram2/A_REN : -0.073608 \ren[2] sram2
[hold reg-reg] _33475_/Q -> sram2/A_WEN : -0.066108 \wen[2] sram2
[hold reg-reg] _33476_/Q -> sram2/A_MEN : -0.063164 \men[2] sram2
[hold reg-reg] _33273_/Q -> sram0/A_WEN : -0.051131 \wen[0] sram0
[setup reg-reg] _33115_/Q -> _35853_/D : -0.422574 cfg_lfsr_en \lanes[1].core.commit_data[1]
[setup reg-reg] _33115_/Q -> _35852_/D : -0.198151 cfg_lfsr_en \lanes[1].core.commit_data[0]
```

The flow reported the following errors.

```text
Setup violations found in the following
* nom_slow_1p08V_125C
Hold violations found in the following
* nom_fast_1p32V_m40C
```

### Next physical experiment

1. Remove the event and barrel-shift dependency from the registered byte. Both violating setup bits are lane 1 commit_data. The standalone Yosys SAT check in `python -m verification.rx_identity` extracts the submitted equations and proves that the two RX bytes are identical for all 32-bit shift states, input bits, five-bit widths and directions. The guard bit is discarded. Therefore the existing commit-valid strobe could qualify an unconditional frame_rx data capture. This is a proven identity only. The replacement has not been routed.
2. Target the registered REN, MEN and WEN connections on SRAM0 and SRAM2 with post-route hold repair. The worst path already contains two delay cells. Arrival is 1.100605 ns versus 1.182112 ns required, including 0.250 ns uncertainty. Keep the uncertainty and recheck all corners and the single-register macro boundary after repair.
3. Repeat the complete regression and authorize a new physical build before any merge. No production RTL changes followed the second build.

## Digital checks and limitations

Final generic synthesis counted 15,031 logic cells, 3,380 flops and four SRAMs. Each macro has 44 registered non-clock input bits and 111 constants. All 58 regression tests, 259,072 fuzz clocks, 302,234 checked pin rows, four Bitwuzla induction jobs, four cover jobs and the 100-mutant campaign passed. The reports contain proof logs and reachable traces. They verify the listed properties only.

Both routed binaries passed 16 streaming decoders over 26,650,175 clocks, 8 autonomous programs over 6,905,076 clocks, both 2,000-transaction deep holdouts and a 14,129-row check using the IHP cell models. D learned 10 states with 132 MQ and 4 EQ rounds. E learned 5 states with 34 MQ and 2 EQ rounds. Each binary matched all 76,000 held-out symbols. Host and autonomous capture JSON, both recorder CSVs, both timing-probe files and learner stdout matched byte for byte across the two routed implementations. All local replay used zero-delay functional models.

The preloaded timing program serves as the TX buffer with a tagged eight-bit RX sample register. Eight autonomous tests exercise precompiled waveforms. They do not implement dynamic packet generation with the legacy FIFOs. See the matrix for details. The additive chain remains an isolated Slice 7 candidate, with modeled SS 100-shot RMS of 67.42/67.98 ps. The clamp and median detector were rejected. No picosecond circuit was added to these layouts.

## Judge Arena

Open docs/arena/index.html offline. The first tab performs live Mealy L* learning with product-machine equivalence, a sampled training clock and an idealized timing window. Its witness words are browser simulations. The second tab displays recorded digital evidence from the routed revision. It includes two 512-word dumps and the D/E timing probes. The timing peer is simulated. The page embeds captures.json and requires no server. The independent offline test checks script syntax, data integrity, resource references, 1,000 generated machines, one empty window, all tabs and the narrow viewport.

To reproduce with the evidence archive unpacked, run the following commands in a checkout containing this report.

```text
python -m verification.build_arena inputs/arena-b2
python -m verification.check_arena docs/arena/index.html --browser
```

Node is required for the automated JS checks. The optional browser test uses Playwright and Edge. The page itself has no external dependencies.
