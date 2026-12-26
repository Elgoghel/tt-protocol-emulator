# V2 signoff evidence

[README](../../README.md) · [Proofs](PROOFS.md) · [Protocol tests](TESTS.md) · [Claim ledger](CLAIMS.md)

Every block below is copied from the hosted [GDS run 51892264762](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/51892264762), which built commit `60198eaee59094707d3866153355cde98ed78d60`. GitHub deletes run artifacts after a while, so the lines the README depends on are kept here. These are design-tool reports on a finished layout. No chip has been fabricated or measured.

| Artifact | SHA-256 |
|---|---|
| `GDS_logs.zip` | `36c0c6b69bc75786ad9bb625d1b640dfc47b881e197ddd0621b7a22a9427f4b4` |
| `tt_submission.zip` | `7e9c8b262dadccd80f853e45ecda9560ab1cd1b77335001cee053e5da1b23264` |
| `tt_submission/tt_um_transducer_top.gds` | `d8a57f22baf683222302cdd37e9ec2dbf492b2e98e402c88454b0ffb9dcd1a22` |
| `tt_submission/tt_um_transducer_top.v` (routed netlist) | `3b495458af1a6f37f91ef8186e8135fcf6b2f049a811b342c4c5e9f29d887fba` |

The two archive hashes match the digests printed in the hosted job logs. All nine files under `src/` in the submission archive are byte-identical to this repository.

## Timing

Clock period 16.666 ns, set by [`CLOCK_PERIOD`](../../src/config.json). Post-route parasitics, nominal extraction, three process corners. Values are worst slack in nanoseconds from `runs/wokwi/61-openroad-stapostpnr/<corner>/ws.max.rpt` (setup) and `ws.min.rpt` (hold), line 5.

```text
setup nom_slow_1p08V_125C: 1.28113701051792
hold  nom_slow_1p08V_125C: 0.644048388405763
setup nom_typ_1p20V_25C: 5.782922748792383
hold  nom_typ_1p20V_25C: 0.32173420394064794
setup nom_fast_1p32V_m40C: 7.81820408320056
hold  nom_fast_1p32V_m40C: 0.12081314068890894
```

The slow-corner setup path starts at the `uio_in[7]` pad, so it includes the flow's 3.333 ns external input delay. The worst register-to-register setup slack is 1.4367 ns at the same corner.

## Final metrics

Selected lines of `runs/wokwi/final/metrics.json`. The number at the left is the line in that file.

```text
   6  "design__instance__count": 76774,
  19  "timing__hold__ws__corner:nom_fast_1p32V_m40C": 0.12081314068890894,
  20  "timing__setup__ws__corner:nom_fast_1p32V_m40C": 7.81820408320056,
  37  "timing__hold__ws__corner:nom_slow_1p08V_125C": 0.644048388405763,
  38  "timing__setup__ws__corner:nom_slow_1p08V_125C": 1.28113701051792,
  55  "timing__hold__ws__corner:nom_typ_1p20V_25C": 0.32173420394064794,
  56  "timing__setup__ws__corner:nom_typ_1p20V_25C": 5.782922748792383,
  68  "design__max_slew_violation__count": 0,
  69  "design__max_fanout_violation__count": 3,
  70  "design__max_cap_violation__count": 0,
  79  "timing__hold_vio__count": 0,
  82  "timing__setup_vio__count": 0,
  93  "design__die__area": 1225260,
  95  "design__instance__count__stdcell": 37211,
  97  "design__instance__count__macros": 4,
 103  "design__instance__utilization": 0.715763,
 115  "design__instance__count__class:sequential_cell": 3890,
 117  "design__instance__count__class:multi_input_combinational_cell": 21558,
 124  "design__power_grid_violation__count": 0,
 176  "antenna__violating__nets": 0,
 203  "route__drc_errors": 0,
 211  "design__critical_disconnected_pin__count": 0,
 213  "design__instance__count__class:fill_cell": 39559,
 240  "magic__drc_error__count": 7,
 241  "klayout__drc_error__count": 0,
 242  "magic__illegal_overlap__count": 0,
 246  "design__lvs_error__count": 0,
```

**Reading the counts.** 76,774 placed instances minus 39,559 fill and decoupling cells leaves 37,215, of which four are SRAM macros. 3,890 are flip-flops.

**Three maximum-fanout violations remain** and are not timing violations. **Seven Magic design-rule markers remain.** None is a real violation, as shown below.

## Magic markers

**Result: 0 of 7 are real violations.** They are false positives at the SRAM boundary. The markers are not inside the SRAM. They sit on this design's own Metal2 routing, 0.22 to 0.54 µm outside the frames of the two left-hand macros, so each was checked against the real metal.

**Why Magic flags them.** The hosted flow ran Magic on the placed design plus the SRAM's LEF outline (`MAGIC_DRC_USE_GDS` is false), which does not contain the macro's real wires. The marker coordinates show Magic measuring from the outline as if it were solid metal. The M2.e markers begin at 48.080 µm, exactly the 0.240 µm rule distance from the SRAM frame at 48.320. The right-hand M2.f markers end at 465.560 µm, exactly the 0.600 µm rule distance from the frame at 464.960.

**What the real layout has.** [`magic_markers.py`](magic_markers.py) reads the hosted GDS and measures the metal at each marker:

| Rule | x, µm | y, µm | Nearest SRAM metal | Nearest metal of any kind | Real violation |
|---|---|---|---:|---:|---|
| M2.f | 47.900 to 48.100 | 469.240 to 670.065 | 0.325 µm | 0.275 µm | No |
| M2.f | 465.500 to 465.560 | 521.365 to 664.715 | 0.640 µm | 0.275 µm | No |
| M2.f | 465.500 to 465.560 | 469.240 to 503.855 | 2.105 µm | 0.280 µm | No |
| M2.f | 47.900 to 48.100 | 19.465 to 216.620 | 0.325 µm | 0.275 µm | No |
| M2.f | 465.500 to 465.560 | 173.185 to 217.280 | 0.850 µm | 0.275 µm | No |
| M2.e | 48.080 to 48.100 | 469.240 to 661.065 | 0.325 µm | 0.280 µm | No |
| M2.e | 48.080 to 48.100 | 25.455 to 216.620 | 0.325 µm | 0.275 µm | No |

- **M2.e** needs 0.24 µm. The closest metal within 1 µm of any marker is 0.275 µm away.
- **M2.f** needs 0.6 µm, but only next to Metal2 wider than 5 µm. The whole tile, SRAMs included, has no Metal2 shape that wide, so the rule cannot apply.

**Cross-check.** The KLayout deck contains both rules and runs on the real GDS. The hardening log shows `Executing rule M2.e` and `Executing rule M2.f` with a total of 0 errors. The Precheck log shows the same two rules and an empty error list.

[`ERROR_ON_MAGIC_DRC`](../../src/config.json) is false in this flow, so Magic's count never blocks a build. That is why the markers were checked by hand here. Whole report, `runs/wokwi/68-magic-drc/reports/drc.magic.rpt`:

```text
tt_um_transducer_top
----------------------------------------
Metal2 > 10.0um with runlength > 10.0um spacing to unrelated m2 < 120 (M2.f)
----------------------------------------
 47.900um 469.240um 48.100um 670.065um
 465.500um 521.365um 465.560um 664.715um
 465.500um 469.240um 465.560um 503.855um
 47.900um 19.465um 48.100um 216.620um
 465.500um 173.185um 465.560um 217.280um
----------------------------------------
Metal2 > 0.39um with runlength > 1.0um spacing to unrelated m2 < 48 (M2.e)
----------------------------------------
 48.080um 469.240um 48.100um 661.065um
 48.080um 25.455um 48.100um 216.620um
----------------------------------------
[INFO] COUNT: 7
[INFO] Should be divided by 3 or 4
```

## Stock SRAM macros

The hardening plugin [hashes the macro LEF and GDS](../../librelane_plugin_sram_pdn.py) that the flow actually reads and stops on any difference. [`src/config.json`](../../src/config.json) points at the PDK's own files. From the hosted log, with the runner's install prefix cut:

```text
Stock LEF SHA256 6e483caff960deaeb97e69a205bbb811b94b4aba15d27d48658e9d5248733cfd e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_sram/lef/RM_IHPSG13_1P_512x32_c2_bm_bist.lef
Stock GDS SHA256 c0da50c3e63190f49776e0f5127ae241500605f2f6c9cf6000b625a0772560d1 e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_sram/gds/RM_IHPSG13_1P_512x32_c2_bm_bist.gds
```

Power still reaches the macros through project-specific routing: added Metal4 stripes and Metal3 crossbars drawn in the tile, outside the macro files. That is a custom flow step. It does not edit the SRAM.

## Layout versus schematic

```text
Final result: Circuits match uniquely.
```

## Tiny Tapeout Precheck

`results.md` from the `precheck_reports` artifact:

| Check | Result |
|-----------|--------|
| KLayout pin label overlapping drawing | ✅ |
| KLayout SG13CMOS5L DRC | ✅ |
| KLayout zero area | ✅ |
| KLayout Checks | ✅ |
| Pin check | ✅ |
| Boundary check | ✅ |
| Layer check | ✅ |
| Cell name check | ✅ |
| Analog pin check | ✅ |
| Verilog syntax check | ✅ |

## Hosted gate-level test

The hosted job runs one cocotb test, a UART loopback, on the routed netlist. The broader gate-level tests were run separately and are in [TESTS.md](TESTS.md).

```text
** test.uart_loopback             PASS       19290.90           2.68       7186.62  **
** TESTS=1 PASS=1 FAIL=0 SKIP=0              19290.90           2.69       7179.77  **
```

## Cells by master

```text
│ RM_IHPSG13_1P_512x32_c2_bm_bist                                │ 4           │
│ sg13cmos5l_a21o_1                                              │ 305         │
│ sg13cmos5l_a21oi_1                                             │ 3802        │
│ sg13cmos5l_a21oi_2                                             │ 1           │
│ sg13cmos5l_a221oi_1                                            │ 416         │
│ sg13cmos5l_a22oi_1                                             │ 708         │
│ sg13cmos5l_and2_1                                              │ 436         │
│ sg13cmos5l_and3_1                                              │ 76          │
│ sg13cmos5l_and4_1                                              │ 35          │
│ sg13cmos5l_antennanp                                           │ 285         │
│ sg13cmos5l_buf_1                                               │ 3718        │
│ sg13cmos5l_buf_16                                              │ 133         │
│ sg13cmos5l_buf_2                                               │ 247         │
│ sg13cmos5l_buf_4                                               │ 37          │
│ sg13cmos5l_buf_8                                               │ 900         │
│ sg13cmos5l_decap_4                                             │ 5851        │
│ sg13cmos5l_decap_8                                             │ 15266       │
│ sg13cmos5l_dfrbpq_1                                            │ 3890        │
│ sg13cmos5l_dlygate4sd3_1                                       │ 5381        │
│ sg13cmos5l_fill_1                                              │ 9841        │
│ sg13cmos5l_fill_2                                              │ 8601        │
│ sg13cmos5l_inv_1                                               │ 1061        │
│ sg13cmos5l_inv_2                                               │ 1           │
│ sg13cmos5l_mux2_1                                              │ 944         │
│ sg13cmos5l_mux4_1                                              │ 147         │
│ sg13cmos5l_nand2_1                                             │ 1557        │
│ sg13cmos5l_nand2_2                                             │ 1           │
│ sg13cmos5l_nand2b_1                                            │ 459         │
│ sg13cmos5l_nand3_1                                             │ 435         │
│ sg13cmos5l_nand3b_1                                            │ 46          │
│ sg13cmos5l_nand4_1                                             │ 131         │
│ sg13cmos5l_nor2_1                                              │ 2777        │
│ sg13cmos5l_nor2_2                                              │ 2           │
│ sg13cmos5l_nor2b_1                                             │ 329         │
│ sg13cmos5l_nor3_1                                              │ 549         │
│ sg13cmos5l_nor3_2                                              │ 1           │
│ sg13cmos5l_nor4_1                                              │ 195         │
│ sg13cmos5l_nor4_2                                              │ 1           │
│ sg13cmos5l_o21ai_1                                             │ 2794        │
│ sg13cmos5l_or2_1                                               │ 225         │
│ sg13cmos5l_or3_1                                               │ 50          │
│ sg13cmos5l_or4_1                                               │ 28          │
│ sg13cmos5l_tiehi                                               │ 4022        │
│ sg13cmos5l_tielo                                               │ 318         │
│ sg13cmos5l_xnor2_1                                             │ 482         │
│ sg13cmos5l_xor2_1                                              │ 286         │
```
