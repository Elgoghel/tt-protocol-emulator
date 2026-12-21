# Verification and limits

[Lane source](compiler/protocols/lanes.py) · [Historical reports](docs/history/) · [Frozen hardware manifest](docs/FROZEN_SILICON_MANIFEST.json) · [Ubuntu workflow](.github/workflows/frozen.yaml)

## Default-branch rebuild

[The cmos5l build of 4afff51](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50707033032) passed hardening, all 10 Precheck items and hosted gate-level simulation. Both builds used Tiny Tapeout action revision `715292c32fb10dbb8efe8e4378e66828e6977c05`. The routed netlist is byte-identical to 144c159. Its SHA-256 is `6a763b3b5fdd72c5a50c4720bcedeb08ced18ec5eb97871f6f10e140bad7fd6c`.

| Layout | SHA-256 |
|---|---|
| Original 144c159 | `292651ccdbd981a3d5eddaf8e01e3b68acc28f217755c40e2cbf7e717d4ea08e` |
| Rebuilt 4afff51 | `934bfee1246872cbced3c0ca99b8ec5ebfb40e7bbb656faee1c2572c168e31af` |
| Both with date fields zeroed | `73a8177c1691944efdab431ed72021b54bbab724513b2b1f85be0e8c95e3ecc4` |

Only the dates in 194 GDS library and structure headers changed. The comparison walked each big-endian record by length, zeroed only the 24 date bytes in each 28-byte BGNLIB or BGNSTR record and compared all remaining bytes including padding. The original manifest and quick-check reference remain pinned to 144c159.

All three timing corners matched. The raw Magic report was identical and the same 16 markers reconciled against the rebuilt shapes. All 543 retained cells and 378 positive delay steps matched the original extraction. The two Yosys equivalence proofs passed again for 3,807 paired flip-flops.

**Protocol limits.** The I²C controller uses a fixed period and cannot wait for arbitrary target clock stretching. The stretching target was tested with a separate external controller. SPI peers use synchronized starts. An independently clocked SPI slave remains unverified. See [program assumptions](PROGRAMMING.md).

## Reproduce the checks

Use a full Git checkout. The tested environment uses Python 3.12 with assertions enabled, Node.js, GitHub CLI, and OSS CAD Suite 2026-12-13 on PATH. Icarus Verilog and Yosys are used for the gate smoke test. The two older experimental timing fixtures depend on Icarus delay semantics. Ubuntu's Icarus 12 disagreed with the pinned version. The CI job runs the unmodified timing assertions on the pinned toolchain.

```sh
git -c core.autocrlf=false clone --branch cmos5l https://github.com/Elgoghel/tt-protocol-emulator.git
cd tt-protocol-emulator
python -m pip install pytest numpy scipy pyyaml
python -m verification.lanes
python verify_submission.py --quick
python -m pytest -q sim
```

The lane command needs no downloaded layout. Quick verification additionally needs authenticated `gh` to download the [original submission artifact](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) while available, or a local copy of that artifact at `build/tt_submission.zip`. The typical corner timing library is downloaded and hash checked on first use. Network time varies.

- **Live on every quick run.** The [pin driver](sim/lane_bus.py) executes all eleven new lane cases on packaged Verilator-WebAssembly, including dynamic ACK decisions, FIFO readback and comparisons against separate runs. It compares regenerated waveform files with the routed captures. Icarus exercises 348 pin rows on the gate model. Node tests 1,000 software machines.
- **Evidence checks.** Quick verifies hardware hashes, 543 preserved structures, the 10 recorded precheck results, waveforms and prior formal logs. It does not rerun routing or the formal solvers. CI separately builds the frozen Verilog into WebAssembly, compares 35,073 cycles with native Verilator, and runs the entire pytest suite.
- **Independent field decoding.** On Ubuntu install sigrok-cli and libsigrokdecode4, then run `python verification/decode_lanes.py`. It samples each committed VCD at 60 MHz and checks UART starts, stops and bytes, SPI transfers in both directions, and I²C addresses, data and ACK/NACK decisions. The [19 transcripts](docs/lanes/sigrok/) include commands and exit codes. MISO is presented as a separate data line to the SPI decoder. No replacement bytes are supplied.

To regenerate the routed evidence after quick preparation, set VERILATOR_ROOT to the installed Verilator data directory and have a C++17 compiler available. These commands compare without overwriting committed traces.

```sh
python -m sim.fastpins build/routed.v
python -m verification.lanes build/routed.v
```

The [full replay requirements](docs/history/FINAL_MARATHON_REPORT.md) include the full route archive and macro LEF. The [later verification record](docs/history/PHASE6.md) supersedes earlier tool availability notes.

## What passed on silicon revision 144c159

The [Tiny Tapeout run](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) belongs to the frozen hardware commit. No physical device has been measured.

| Check | Result |
|---|---|
| [Static timing](docs/signoff8/budget.log), 60 MHz | Slow setup +279.726 ps, fast hold +142.407 ps, zero violations at all three corners |
| [Physical checks](docs/signoff8/budget.log) | Zero routing and KLayout rule errors, illegal overlaps, Netgen layout/schematic mismatches or grid violations |
| [Precheck](docs/signoff8/precheck.md) and hosted gate simulation | 10/10 and pass |
| [Yosys SAT equivalence](docs/history/POST_PNR_LEC.md) | Reset and transition obligations for 3,807 paired flip-flops under a shared initial-state model |
| [Mutation tests](docs/history/MUTATION_REPORT.md) | 131/131 intentional changes detected |

## Deviations from stock flow & full transparency

**SRAM abstract.** A LEF is an abstract map of pins and blocked areas. GDS encodes the fabricated shapes. The [hardening plugin](librelane_plugin_sram_pdn.py#L71-L89) checks the original macro file hashes and writes a run-local LEF. [The correction](sram_abstract.py) splits 32 Metal4 obstruction rectangles at aligned VDD! and VDDARRAY! columns. It leaves the pin rectangles, PDK installation and original macro GDS intact. A stripe extension step adds physical metal. The plugin checks the completed grid and handles an escaping issue in Netgen's supply-name JSON.

**What the geometry establishes.** The [audit](verification/layout_evidence.py) reads the submitted GDS and final placement and routing file (DEF). [Its output](docs/lanes/layout.txt) shows 32 empty gaps with Metal4 ends and 240 nm side clearance in the source macro. Each placed SRAM uses 17 bridges. All 57 VPWR and 57 VGND stripes were found in top-level Metal4. No stripe overlapped the opposite rail's macro pins. After subtracting those stripes, no top-level Metal4 remained in the four interiors inset by 0.5 µm. The [signal-route check](verification/check_sram_m4.py) independently counted zero interior signal segments and reported zero VGND shorts there. This comparison does not by itself establish electrical connectivity. Netgen, grid checks and the [voltage-drop report](docs/signoff8/budget.log) are separate evidence.

**Magic.** The abstract DEF/LEF design-rule check ran with fatal handling disabled. Some markers extend outside the nominal macro boundary. The [read-only comparison](docs/audit_sram_markers.py) checked the actual geometry at [all 16 locations](docs/signoff8/audit.log). Two M2.e locations had no offending spacing pairs. Three M2.f and eleven M3.f locations had no triggering wide neighbors. The separate Magic illegal-overlap and physical KLayout checks remained mandatory. The [competition FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq) warns about LEF-only power fixes and discusses internal SRAM markers. It does not explicitly approve this project's deviations. Organizer acceptance remains open.

**Cell count.** The final DEF has 78,742 placed instances. Excluding 20,017 fillers and 20,349 decoupling cells leaves 38,376 instances including four SRAMs. The [breakdown](docs/lanes/layout.txt) separates logic, registers, delays, drive and physical support. The 71.30% non-fill die area includes the macros. It is not a logic utilization claim. The four unused experimental HDL modules are `tt_chain_ring.v`, `tt_sector_clamp.v`, `tt_subcycle_32x8_macro.v` and `tt_subcycle_ring11_macro.v`. Their directory also contains two support files. None appears in [info.yaml](info.yaml).

For the geometry check provide the original tt_submission.zip and GDS_logs.zip from the frozen run, and macro.lef and macro.gds for RM_IHPSG13_1P_512x32_c2_bm_bist at IHP-Open-PDK revision `e73adb4045731ddec21634146d536380057f6a26` in build. The scripts reject mismatched macro hashes.

```sh
python -m pip install klayout==0.30.14
python -m verification.layout_evidence
python docs/audit_sram_markers.py build/GDS_logs.zip
```

## AI use

AI coding agents helped implement the RTL, compiler, fixtures, physical fixes, test programs and documentation. Shared assumptions can affect both implementations and tests. The public pin traces, external decoders, separate equivalence checks and physical reports allow independent review. History includes [the original coverage matrix](docs/history/SIGROK_VERIFICATION.md) and [device-recovery experiments](docs/history/RECOVERY.md).
