# Slice 6D • Four-SRAM timing closure at 60 MHz

[Run 1](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50219044142) passed GDS, all ten Precheck checks, hosted gate-level simulation (one test, zero failures or skips) and viewer on 3c3fa2de6d343c78a78df12c487d8f4622abb1ad. Test and docs passed. One of two authorized layout runs was used. No promotion or experimental macro integration.

## Extraction

| Corner | Setup worst ns | Hold worst ns | Setup / hold TNS ns | Violations |
|---|---:|---:|---:|---:|
| FF | +7.216631497 | +0.147816763 | 0 / 0 | 0 / 0 |
| TT | +5.156184958 | +0.315745550 | 0 / 0 | 0 / 0 |
| SS | +0.346854999 | +0.586559040 | 0 / 0 | 0 / 0 |

These are signed worst slacks. Negative-only WNS is zero. SS improved by 451.982 ps against d4d79be. The limiting path is now uio_in[5] to coverage[0][16]. The runner-up from cfg_lfsr_en to counters[58] has +0.348834 ns. FF hold rose from about 141.6 ps to 147.817 ps with identical physical configuration.

KLayout DRC, routing DRC, Netgen LVS, max capacitance, fanout, slew, antenna nets/pins, illegal overlaps and power grid violations all report zero. VPWR and VGND worst IR drop are 0.370 and 0.263 mV. Non-fill occupancy is 66.74477% of die and 67.6885% of core.

Magic DEF/LEF reported 13 markers (one M2.f and twelve M3.f). Running docs/audit_sram_markers.py on GDS_logs.zip reconciled every box with zero wide neighbors in the merged GDS geometry. This diagnostic leaves the raw Magic count intact. No checks were disabled.

GDS SHA-256 `42d4ab8af04772aea2cfb1774f72dd6de9c87c468183148a53482d446db360f7`

Netlist SHA-256 `6d0719ddfdb4610c242ea1f7998593cf46f966f2bdcc063eb437d9fd1c9f2fe0`

## What changed

Restored src/tt_lane.v and model/runtime.py from d4d79be before editing. These were the only differences under src and model. The intervening Slice 6C tools and evidence were retained. The complete trace word is captured one clock before the pointer and trigger decision. The decision uses the staged mismatch bits. Freeze and pointer visibility move one clock later, while the recorded timestamps and number of post-trigger samples stay unchanged. STOP drains the final sample. The witness payload samples until first divergence and is masked until that flag is set. It remains visible on the original fault edge. The LFSR, CAM, RX/TX and SRAM buffering configuration are unchanged from d4d79be.

## Baseline slow setup paths

Run `python -m verification.slow_paths GDS_logs.zip` on d4d79be. Cell arcs count X/Y outputs before capture, including buffers and delay gates. Logic excludes buffers and delay gates.

| From | To | Slack ns | Cell arcs | Logic | Instances |
|---|---|---:|---:|---:|---|
| uio_in[0] | wdata[2][12] | -0.105127 | 50 | 20 | uio_in[0] -> _31670_ |
| uio_in[0] | frozen | +0.103304 | 49 | 22 | uio_in[0] -> _31825_ |
| uio_in[0] | lanes[0].core.witness[30] | +0.104777 | 50 | 21 | uio_in[0] -> _33682_ |
| uio_in[0] | lanes[0].core.witness[31] | +0.114250 | 50 | 21 | uio_in[0] -> _33683_ |
| uio_in[0] | lanes[0].core.witness[18] | +0.119012 | 50 | 21 | uio_in[0] -> _33670_ |
| uio_in[0] | lanes[0].core.witness[17] | +0.172141 | 50 | 21 | uio_in[0] -> _33669_ |
| uio_in[0] | lanes[0].core.witness[19] | +0.188049 | 50 | 21 | uio_in[0] -> _33671_ |
| uio_in[0] | lanes[0].core.witness[23] | +0.265915 | 50 | 21 | uio_in[0] -> _33675_ |
| uio_in[0] | lanes[0].core.witness[22] | +0.266343 | 50 | 21 | uio_in[0] -> _33674_ |
| uio_in[0] | lanes[0].core.witness[29] | +0.272358 | 50 | 21 | uio_in[0] -> _33681_ |
| uio_in[0] | lanes[0].core.rx_shreg[7] | +0.273381 | 48 | 19 | uio_in[0] -> _33442_ |
| uio_in[0] | lanes[0].core.witness[20] | +0.282968 | 50 | 21 | uio_in[0] -> _33672_ |
| uio_in[0] | remaining[6] | +0.285063 | 49 | 22 | uio_in[0] -> _31833_ |
| uio_in[0] | remaining[1] | +0.287175 | 49 | 22 | uio_in[0] -> _31828_ |
| uio_in[0] | lanes[0].core.rx_shreg[8] | +0.305104 | 48 | 19 | uio_in[0] -> _33443_ |
| uio_in[0] | lanes[0].core.witness[24] | +0.334971 | 50 | 21 | uio_in[0] -> _33676_ |
| trace_mode[0] | counters[57] | +0.335069 | 43 | 22 | _32244_ -> _32039_ |
| uio_in[0] | remaining[4] | +0.336982 | 49 | 22 | uio_in[0] -> _31831_ |
| uio_in[0] | lanes[0].core.witness[25] | +0.338334 | 50 | 21 | uio_in[0] -> _33677_ |
| uio_in[0] | remaining[7] | +0.340448 | 49 | 22 | uio_in[0] -> _31834_ |

The archived 1,000 worst endpoint paths contain no cfg_lfsr_en launch. The last row of that report cannot bound an omitted launch path to a shared endpoint. `python -m verification.cfg_slack GDS_logs.zip` estimates +0.4174 ns to counters[57] over 818 register sinks. This replaces a preliminary estimate that omitted derating. The calculation uses rounded SDF arcs, separate transition senses, 0.95/1.05 derates and 250 ps uncertainty. It omits common clock pessimism removal. On Run 1 it estimates +0.2839 ns on the same path that OpenSTA reports at +0.348834 ns including 62.611 ps of common clock correction. Only the extracted STA report determines signoff.

## Run 1 slow setup paths

| From | To | Slack ns | Cell arcs | Logic | Instances |
|---|---|---:|---:|---:|---|
| uio_in[5] | coverage[0][16] | +0.346855 | 47 | 18 | uio_in[5] -> _36233_ |
| cfg_lfsr_en | counters[58] | +0.348834 | 42 | 21 | _33371_ -> _33284_ |
| uio_in[5] | lanes[0].core.tx_shreg[18] | +0.386899 | 46 | 19 | uio_in[5] -> _34729_ |
| uio_in[5] | coverage[0][2] | +0.418689 | 47 | 18 | uio_in[5] -> _36247_ |
| uio_in[5] | lanes[0].core.rx_shreg[18] | +0.499410 | 45 | 18 | uio_in[5] -> _34697_ |
| uio_in[5] | lanes[0].core.rx_shreg[17] | +0.532841 | 45 | 18 | uio_in[5] -> _34696_ |
| uio_in[5] | lanes[0].core.tap_q[1] | +0.564858 | 44 | 17 | uio_in[5] -> _34617_ |
| ui_in[1] | reply[5] | +0.577025 | 47 | 9 | ui_in[1] -> _33378_ |
| uio_in[5] | fine[0][5] | +0.592095 | 44 | 17 | uio_in[5] -> _34775_ |
| uio_in[5] | fine[0][2] | +0.597495 | 44 | 17 | uio_in[5] -> _34772_ |
| uio_in[5] | fine[0][4] | +0.605150 | 44 | 17 | uio_in[5] -> _34774_ |
| uio_in[5] | fine[0][3] | +0.616520 | 44 | 17 | uio_in[5] -> _34773_ |
| uio_in[5] | lanes[0].core.tx_shreg[30] | +0.664217 | 45 | 19 | uio_in[5] -> _34741_ |
| uio_in[5] | lanes[0].core.tx_count[3] | +0.664384 | 43 | 19 | uio_in[5] -> _34655_ |
| uio_in[5] | lanes[0].core.tx_shreg[29] | +0.670370 | 45 | 19 | uio_in[5] -> _34740_ |
| uio_in[5] | lanes[0].core.tx_shreg[12] | +0.670870 | 45 | 19 | uio_in[5] -> _34723_ |
| uio_in[5] | lanes[0].core.tx_shreg[14] | +0.672804 | 45 | 19 | uio_in[5] -> _34725_ |
| uio_in[5] | lanes[0].core.crc[4] | +0.675477 | 44 | 18 | uio_in[5] -> _34667_ |
| uio_in[5] | lanes[0].core.crc[5] | +0.683398 | 44 | 18 | uio_in[5] -> _34668_ |
| uio_in[5] | lanes[0].core.crc[2] | +0.684324 | 44 | 18 | uio_in[5] -> _34665_ |

## Verification

The original 58 tests and separate trace boundary test passed before push. A complete rerun passed 59 tests. Post depths 0, 1, 64 and 511 were exercised. The full pin test passed 302,234 rows including 259,072 codec and prefix clocks. Bitwuzla passed four induction and four cover jobs. The mutation campaign killed 100/100. Verilator lint and Yosys synthesis passed with four registered SRAM interfaces and zero input violations. The lane equivalence check passed.

Routed functional runs passed 16 protocol tests, eight Fixed Waveform Playback and the reactive CAM control. SRAM alone missed 4,096/4,096 deadlines and CAM missed none at both tested spacings. Target D used 132 MQ, four EQ, ten states and 20 SRAM rows. E used 34 MQ, two EQ, five states and ten rows. Each passed 2,000 holdouts (38,000 symbols) with zero mismatches and all 512 trace words verified.

The three SDF-derived Icarus replays each passed 5,372 UART and 14,017 L* clocks with no annotation errors or warnings. Clock probes measured 190/270/403 ps at FF/TT/SS. The [Slice 6C compatibility method](SLICE6C_REPORT.md) converts interconnect and SRAM delays, combines conditional arcs and uses functional cell models. Icarus does not enforce timing checks here. STA supplies timing signoff. The wider protocol suite used zero-delay functional replay. No silicon measurements were taken.

The offline Arena passed 1,000 machine checks, JSON and HTML validation, browser navigation and the mobile width check. The review decision is whether to promote this exact implementation before starting Slice 7.
