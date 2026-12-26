# Signal Lab audit resolution

All 26 flaws from the audit of 2026-12-25 are addressed. 24 are closed and checked on this branch. Flaw 25 is only softened, because the slow part is Tiny Tapeout's own viewer. The fix for flaw 26 is in the code but could not be looked at from this machine, which cannot reach that viewer.

| Commit | What it is |
|---|---|
| `fa2bba8` | The V2-native build recovered from the local worktree, on top of `60198ea` |
| `1263cc9` | This overhaul: three one-click demos, live protocols, SRAM budget, inspector drawer |

## The 26 flaws

| # | Flaw | Fix | Commit | Checked by |
|---:|---|---|---|---|
| 1 | Run button off-screen | Three demo buttons at the top. The result, SRAM meter and Download button fit on one screen at 1440x900 and 1280x800 | `1263cc9` | `heroes` |
| 2 | Page runs itself, ending shown first | Nothing runs before a click. First paint says "Ready. Pick a demo." | `fa2bba8`, `1263cc9` | `heroes`: zero runs on load |
| 3 | Log replayed on timers | Each line appears as the chip reaches it. No staged delays | `fa2bba8` | `verify`: only two timers in the source, for a download URL and the Copy label |
| 4 | No live waveform | Pin waveform with zoom, pan, cursor and overview strip | `fa2bba8`, strip in `1263cc9` | `heroes`: pixels change on each run |
| 5 | No fault to inject | "Catch a Wrong Reply", and an inject button after any run | `fa2bba8`, `1263cc9` | `preset`: every fault site in three devices |
| 6 | No Verilog or VCD from the user's run | Copy, Download .v, .vcd and certificate come from the current run | `fa2bba8`, protocols in `1263cc9` | Icarus, Yosys and the VCD reader on the downloaded files |
| 7 | Switch demo missing | It is the wrong-reply demo: 14 states, 28 rules, caught at clock 643 | `fa2bba8`, `1263cc9` | `heroes` |
| 8 | Hidden machine visible | Table stays masked, state count included, until "Reveal hidden chip" | `fa2bba8`, comparison table in `1263cc9` | `preset`: no hidden cell on the page before the reveal |
| 9 | Timing window plots its own input | Removed | `fa2bba8` | `verify`: banned word list |
| 10 | Bad input blanks cards, error off-screen | The cell turns red and the reason sits by the Run button | `fa2bba8`, `1263cc9` | `preset`: four bad inputs |
| 11 | Edits leave a stale "Complete" | Any edit clears the result and says "Modified. Click Run Discovery." | `fa2bba8`, `1263cc9` | `preset` |
| 12 | Clicked row leaves waveform out of view | Waveform is pinned beside the table | `fa2bba8` | Looked at with the last row clicked |
| 13 | Footer mid-page | One note at the bottom of the live tab | `fa2bba8`, `1263cc9` | Screenshots |
| 14 | Empty left column | Equal-height cards. The device editor moved into the drawer | `1263cc9` | Screenshots |
| 15 | Download buttons misaligned | Buttons sit in the header of the file they save | `fa2bba8`, `1263cc9` | Screenshots |
| 16 | Charts stretched and soft | Canvases draw at the screen's real pixel size and redraw on resize | `fa2bba8` | Screenshots at 2x, and phone size |
| 17 | Six flat recorder channels | Recorder shows only signals that matter, centred on the mismatch | `fa2bba8` | `9_recorder` |
| 18 | Graph arrows unlabelled | Every arrow shows input / reply | `fa2bba8` | Screenshots |
| 19 | "Autonomous" against "Fixed Waveform" | Both removed | `fa2bba8` | `verify`: banned word list |
| 20 | PASS beside "killed" | Mutation table removed | `fa2bba8` | Evidence tab |
| 21 | Unexplained terms | All eight are gone | `fa2bba8` | Searched the built page, zero hits |
| 22 | "42/42" above 43 rows | V2 tiles and a 25-row table replace both | `fa2bba8` | Evidence tab |
| 23 | No links or preview tags | Repo and layout links in the header, preview title and text in the head | `fa2bba8` | `verify` checks the links |
| 24 | Root page redirect loses Signal Lab | The root page stays put, with a Signal Lab button | `fa2bba8` | Opened it |
| 25 | Layout takes 10.7 s | **Softened only.** The header says it takes about 10 seconds, and the links work meanwhile | `1263cc9` | Header only |
| 26 | Viewer panel covers the chip | Panel starts hidden, with a "Layer controls" button | `fa2bba8` | **Not seen here.** The network blocks the viewer |

## Results

| Check | Result |
|---|---|
| Browser suite, all three demos at 1440x900, 1280x800 and 390x844 | PASS, no console output, no sideways scroll, no clipped control |
| 60 random mystery chips in a row | 60 exact clones, 60 faults caught |
| Blind machines on the compiled chip | 128 machines, 904 faults, each on its exact clock |
| Live protocols | 195 of 195: 128 I2C addresses, 64 SPI sessions, 3 UART rates |
| Exported protocol Verilog against the chip's pins | 82 sessions, 557,434 clocks, no difference in Icarus |
| State limits and compare point, `arena_limits.cjs` | 170-state clone, 32-state blind learning, 171 and 33 refused |
| Yosys | 8 programs synthesize with no latches |
| Compiled chip against native Verilator from `src` | 1,158,660 clocks, no difference |
| Compiled chip against the V2 reference trace | 42,061 clocks, 0 mismatches |

## Run it

    python3 -m verification.frozen_arena
    python3 -m verification.check_arena --browser
    python3 -m sim.fastpins && node verification/arena_protocols.cjs 1 --native

Needs Icarus, Yosys, GTKWave, Node and Playwright. On Linux, set `CHROMIUM` to a Chromium binary if Playwright has none.

## Limits to know

- **State limits.** Each lane has 512 words of SRAM (8 KiB across the four lanes). Shadow mode holds 32 states, because the mismatch witness has 5 state bits. A clone running alone has room for 170 states at 3 words each. Learning stops at 32, because each guess is checked in shadow mode.
- **Shadow mode compares once per symbol.** The compare lands on the clock the clone's rule fires, clock 3 of 16. A one-clock flip there is caught. The same flip on any other clock of the symbol is not. The demo flips the reply for the rest of the symbol.
- **Protocol partners are models.** The I2C, SPI and UART hosts are JavaScript wired to the chip's pins. Nothing here was measured on silicon.
- **`verify_submission.py --quick` checks V2.** It pins the source, layout and signoff record to `60198ea`. It needs the README branch too, because the old V3 guides on this branch alone have broken links.
- **Files outside the app folder** changed only where they read the page or its data: `verify_submission.py`, `verification/check_phase6.py`, `scripts/v2_parity.cjs` and `scripts/viewer.html`. V2 evidence was added in `docs/v2/`.
- **The live site still has the V3 page.** Pages deploys from `cmos5l`, which was not touched.

Screenshots are in [`screens/`](screens/).
