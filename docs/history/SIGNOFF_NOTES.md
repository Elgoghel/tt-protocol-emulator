# SRAM boundary checks and antenna headroom

## Scope

The [a62ea3a GDS run](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50004535057) failed because the Magic DEF/LEF check flagged 21 markers. The IHP KLayout deck found **zero GDS violations**. Netgen reported a unique circuit match and Magic extraction found zero illegal overlaps. Both power nets passed the completed grid and post-route IR checks. These statements apply to the GDS identified below. Every later revision needs a fresh check.

This project keeps Magic's abstract DRC report for diagnostics with `RUN_MAGIC_DRC` enabled and `ERROR_ON_MAGIC_DRC` false. The separate physical KLayout DRC, Magic illegal-overlap check, Netgen LVS and completed-grid connectivity and IR checks remain mandatory. The GDS is unchanged by this audit. No marker or mismatch is deleted. The [competition FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq) identifies KLayout as the shuttle check and addresses SRAM-internal Magic markers. Eleven of the markers here extend beyond the macro. The geometric evidence for those markers is presented separately below.

## Reproduction

Download the [GDS_logs artifact](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50004535057/artifacts/17095106613) while it is retained. With Python and klayout 0.30.14 installed, run the following from the project root.

```sh
python docs/audit_sram_markers.py GDS_logs.zip
```

The script reads `runs/wokwi/66-magic-drc/reports/drc.magic.rpt` and `runs/wokwi/final/gds/tt_um_transducer_top.gds` from the reference archive. For later builds it locates the Magic report by filename. The layout database unit is 1 nm. The script checks the top cell, marker count, known rule names and the coverage of the specific pin shapes. A new rule, pin location or wide neighbor requires review. This comparison complements the complete IHP rule deck.

## Ten M2.d area markers

The [IHP SRAM LEF](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13g2/libs.ref/sg13g2_sram/lef/RM_IHPSG13_1P_512x32_c2_bm_bist.lef) abstracts the five A_DOUT[18] through A_DOUT[22] ports on each SRAM as squares 0.260 µm on a side. Both macros are FS, at (228.160, 3.780) and (947.520, 3.780) µm. Their pin faces are at y = 195.120 µm. Each 0.0676 µm² abstract port lies entirely inside a single **3.7771 µm²** connected physical Metal2 polygon. No port area is uncovered. The small LEF port is only the routing access area.

## Two M2.f and nine M3.f spacing markers

The [Mn.f rule](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13g2/libs.tech/klayout/tech/drc/rule_decks/beol/5_17_metaln.drc) requires a line wider than 10 µm with parallel run above 10 µm for the 0.60 µm spacing condition. The abstract blockage at the pin face can look like wide metal. We recursively collected the actual Metal2 (10/0) and Metal3 (30/0) shapes across the hierarchy and merged touching polygons per layer. Applying the deck's 5 µm erosion followed by 5 µm dilation produced zero qualifying shapes on either layer. Every marker expanded by 600 nm therefore had zero wide neighbors. The physical geometry lacks the required wide-line condition.

### KLayout output for a62ea3a

Bounding boxes are (x1, y1, x2, y2) in nm. Areas are nm².

```text
GDS SHA-256 734f4ff71658ba72da3447c24bb0de0712e094efb43a07382aa9e839ac6046b2
M2 merged 70383 wide 0
M2.f (407900, 195120, 408100, 205125) wide neighbors 0
M2.f (1139900, 195120, 1140100, 205125) wide neighbors 0
M2.d (487800, 194860, 488060, 195120) sram0/A_DOUT[18] nm2 3777100 uncovered 0
M2.d (499040, 194860, 499300, 195120) sram0/A_DOUT[19] nm2 3777100 uncovered 0
M2.d (510280, 194860, 510540, 195120) sram0/A_DOUT[20] nm2 3777100 uncovered 0
M2.d (521520, 194860, 521780, 195120) sram0/A_DOUT[21] nm2 3777100 uncovered 0
M2.d (532760, 194860, 533020, 195120) sram0/A_DOUT[22] nm2 3777100 uncovered 0
M2.d (1207160, 194860, 1207420, 195120) sram1/A_DOUT[18] nm2 3777100 uncovered 0
M2.d (1218400, 194860, 1218660, 195120) sram1/A_DOUT[19] nm2 3777100 uncovered 0
M2.d (1229640, 194860, 1229900, 195120) sram1/A_DOUT[20] nm2 3777100 uncovered 0
M2.d (1240880, 194860, 1241140, 195120) sram1/A_DOUT[21] nm2 3777100 uncovered 0
M2.d (1252120, 194860, 1252380, 195120) sram1/A_DOUT[22] nm2 3777100 uncovered 0
M3 merged 20138 wide 0
M3.f (306340, 195620, 319580, 195720) wide neighbors 0
M3.f (328900, 195620, 342140, 195720) wide neighbors 0
M3.f (443140, 195620, 457820, 195720) wide neighbors 0
M3.f (544900, 195620, 557180, 195720) wide neighbors 0
M3.f (947520, 195620, 994460, 195720) wide neighbors 0
M3.f (994660, 195620, 1157660, 195720) wide neighbors 0
M3.f (1162660, 195620, 1200000, 195720) wide neighbors 0
M3.f (1200000, 195620, 1274500, 195720) wide neighbors 0
M3.f (1329700, 195620, 1341980, 195720) wide neighbors 0
Reconciled 21 markers against the GDS
```

## Fanout before and after routing

The previous driver `_09722_/X` drove eight sinks on net `_01624_` at step 46. At step 48, `ANTENNA_15/A` brought the count to nine. Antenna repair stays on. Synthesized cell names may change on each build.

The reference `runs/wokwi/resolved.json` contains `MAX_FANOUT_CONSTRAINT=8` and no `RSZ_MAX_FANOUT`. Both the step 43 resizer and step 59 OpenSTA reports resolved to `set_max_fanout 8.0000 [current_design]`. LibreLane 3.1.0rc1's [base constraints](https://github.com/librelane/librelane/blob/3.1.0rc1/librelane/scripts/base.sdc) use the same setting for both stages. Lowering it globally without separating the stages would leave no margin for a late diode on a fully loaded net.

The new implementation target is **six**. [signoff.sdc](../../src/signoff.sdc) preserves the original **eight** load limit for final STA and sources LibreLane's complete fallback constraints. It leaves the clock, I/O budgets, driving cells, uncertainty, derates and load checks in place. Review all three final `checks.rpt` files for fanout and capacitance violations in addition to the setup/hold summary. The timing studies under model/ are offline experiments. They do not instantiate an oscillator or change the submitted RTL.
