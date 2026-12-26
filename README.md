# A chip that learns a protocol from its pins

**V2 is a 60 MHz, four-lane ASIC that runs protocols as timed state tables in SRAM, with no CPU. It can probe a digital device it has no description of, load what it learns as a working replacement, catch a wrong reply from a live device on the exact compare clock, and export the result as readable Verilog.**

Built for the [Jane Street protocol emulator competition](https://blog.janestreet.com/protocol-emulator-asic-competition/) on Tiny Tapeout, IHP SG13CMOS5L, 8x4 tiles. Everything below refers to frozen commit [`60198ea`](https://github.com/Elgoghel/tt-protocol-emulator/commit/60198eaee59094707d3866153355cde98ed78d60). All results are from simulation, formal proof and layout signoff. No fabricated chip or FPGA has been measured yet.

## Verified silicon and proof snapshot

| Check | Result | Evidence |
|---|---|---|
| Clock | 60 MHz (16.666 ns) | [Flow configuration](src/config.json) |
| Setup slack, slow corner (1.08 V, 125 °C) | **+1.281 ns**, 0 violations | [Timing](docs/v2-evidence/SIGNOFF.md#timing) |
| Hold slack, fast corner (1.32 V, −40 °C) | **+0.121 ns**, 0 violations | [Timing](docs/v2-evidence/SIGNOFF.md#timing) |
| Size | 3,890 flip-flops, 37,215 cells excluding fill | [Metrics](docs/v2-evidence/SIGNOFF.md#final-metrics) |
| Memory | 4 stock IHP SRAMs, 8 KiB, **0 LEF or GDS edits** | [Macro hashes](docs/v2-evidence/SIGNOFF.md#stock-sram-macros) |
| Tiny Tapeout Precheck | 10 of 10 | [Precheck](docs/v2-evidence/SIGNOFF.md#tiny-tapeout-precheck) |
| Layout rules and connectivity | KLayout 0 errors, LVS 0 errors. 7 Magic markers, all checked, **0 real violations** | [Magic markers](docs/v2-evidence/SIGNOFF.md#magic-markers) |
| Hosted gate-level test | Pass (one UART loopback test) | [Hosted test](docs/v2-evidence/SIGNOFF.md#hosted-gate-level-test) |
| Routed netlist equals RTL | Proved with Yosys SAT, 3,829 register pairs | [Equivalence](docs/v2-evidence/PROOFS.md#routed-netlist-equals-the-rtl) |
| Formal properties | 6 of 6 blocks proved by induction with Bitwuzla | [Proofs](docs/v2-evidence/PROOFS.md#property-proofs) |

[Every number in this README, traced to a file and line](docs/v2-evidence/CLAIMS.md)

## What it does

We connected the chip to a simulated threshold switch. The host knew the wiring, the one-bit symbol format and how to reset it, and nothing about its behavior.

1. **Probe.** The host asked 343 questions through the pins. Each wrong guess was caught in hardware and became the next lesson. It took four rounds.
2. **Clone.** The learned machine has 14 states and 28 rules. Loaded into SRAM, it answered 10,000 valid transactions with no mismatch.
3. **Watch.** We then broke the original switch. The first wrong reply was caught on the exact compare clock, **643**, and the recorder kept the 447 clocks before it.
4. **Export.** The same table became [28 lines of synthesizable case rules](docs/judge/recovered_switch.v), checked exhaustively against the reference at the symbol level.

This ran on the routed netlist, not only the source. [Full output](docs/v2-evidence/TESTS.md#discovering-cloning-and-monitoring-a-switch)

## Why state tables and not a CPU

```mermaid
flowchart LR
  host[Host MCU] -->|tables, bytes| lanes
  subgraph chip[V2 at 60 MHz]
    lanes[4 lanes, each a 512 x 32 SRAM table with timer, FIFOs and 4-entry CAM]
    miter[Shadow comparator]
    rec[512-clock flight recorder]
    lanes -->|predicted level| miter
    miter -->|first mismatch| rec
  end
  lanes <-->|drive and sense| dev[Device under test]
  dev -->|real level| miter
  miter -->|witness: clock, state, event, bits| host
```

An event on a pin or timer selects one 32-bit word. That word sets the pin, the next deadline and the next state. The recorder borrows one lane's SRAM when enabled. [Architecture in detail](docs/ARCHITECTURE_V2.md)

This was a trade, and it has a real cost.

| | Timed programmable core | V2 state-table engine |
|---|---|---|
| Dynamic CRC, checksums, arithmetic | **Better.** A few instructions and a register | No ALU. A 7-bit CRC fits as states, a 16-bit one does not |
| Counting N bytes for arbitrary N | **Better.** One counter register | Costs states, or the host counts |
| Hand-writing a new, math-heavy protocol | **Better.** Ordinary code | Often needs the host in the loop |
| Reaction time | Depends on the instruction path | Fixed: 2 clocks from SRAM, same clock from the CAM |
| Loading a learned state machine | Must be compiled into code | **Direct.** One learned transition is one SRAM word |
| Catching a wrong reply on the exact compare clock | Needs spare cycles or extra hardware | **Built in.** Compared on the edge the rule takes effect |
| Recovering readable hardware | Must be inferred from a program | **Direct.** The table is already a state machine |

The first three rows are decisive for some protocols. A 16-bit CRC has 65,536 possible values and a lane has 512 words, so no clever encoding will fit it. If the job is to hand-write one standalone, math-heavy protocol, a small timed CPU is the better chip.

V2 is built for the other job: finding out what an unknown device does, standing in for it, and proving when it changes. There, the program being nothing but a state machine is what makes the learning, the comparison and the export simple.

## Protocols running on `60198ea`

| Protocol | What was tested | RTL, decoded by sigrok | Routed netlist |
|---|---|---|---|
| I2C target | 128 of 128 addresses, wrong-address and data NACK, repeated START, read back | Pass | Pass |
| SPI target | Modes 0 to 3, full duplex at 10 MHz | Pass | Pass |
| SPI chip-select abort | 60 transfers cut after 0 to 14 clock edges, next transfer clean | Not decoded | Pass |
| UART | 4,800 to 1,000,000 baud, full duplex | Pass | Pass, plus glitch, ±2% baud and overflow |
| I2C controller | 250 kHz, 400 kHz and 1.25 MHz, clock stretching, NACK exit | Pass | Pass |
| Stateful switch | Learned, cloned and monitored as above | Not applicable | Pass |

`sigrok-cli` is an independent upstream decoder, not our checker. [Results](docs/v2-evidence/TESTS.md) · [Programs](compiler/protocols/stride.py)

### Blind protocol gauntlet

<!-- GAUNTLET_RESULTS_SLOT -->
**12 of 12 passed, drawn from 23 eligible `libsigrokdecode` decoders, with zero RTL edits.** 0 partial, 0 failed. The draw was random. The pool and rules were public before the random number existed: they were pushed about nine minutes before drand Quicknet round 35159832. No draw was dropped or repeated.

| Protocol | Result | What was covered | SRAM words of 2,048 | Lanes | Fields checked by sigrok | Routed netlist matches RTL |
|---|---|---|---:|---:|---|---|
| `st7735` | Pass | Display bus: one command and four data bytes per select | 348 | 4 | 80, 0 wrong | Whole run |
| `swim` | Pass | STM8 debug wire: entry and writes, no read command | 442 | 1 | 58, 0 wrong | Whole run |
| `dcf77` | Pass | Radio clock: baseband pulses, no carrier | 497 | 3 | 34, 0 wrong | First 700,000 clocks |
| `cec` | Pass | HDMI control: four-block frames, no arbitration | 381 | 2 | 40, 0 wrong | First 700,000 clocks |
| `ook` | Pass | On-off keying, baseband | 290 | 1 | 336, 0 wrong | First 700,000 clocks |
| `ir_rc6` | Pass | Infrared remote, mode 0, envelope only | 192 | 2 | 48, 0 wrong | First 700,000 clocks |
| `sdcard_sd` | Pass | SD card command line only, no data lines | 985 | 4 | 96, 0 wrong | Whole run |
| `rc_encode` | Pass | PT2262 remote, envelope only | 194 | 2 | 104, 0 wrong | First 700,000 clocks |
| `tlc5620` | Pass | Four-channel DAC writes | 488 | 4 | 136, 0 wrong | Whole run |
| `iec` | Pass | Commodore serial bus: talker only | 1,026 | 3 | 168, 0 wrong | First 700,000 clocks |
| `spdif` | Pass | Digital audio, 48 kHz stereo | 616 | 4 | 2,352, 0 wrong | Whole run |
| `em4305` | Pass | RFID write command as coil drive, no radio or tag reply | 1,336 | 4 | 592, 0 wrong | First 700,000 clocks |

Read the score with these limits:

- It is simulation of the frozen RTL, not a chip on a bench.
- "Pass" means the listed coverage decoded correctly. Several entries cover only part of their standard, as the table says. The host supplies the payload, and the chip makes the framing and timing.
- All programs were written and debugged after the draw. The result shows V2 can be programmed for these protocols, not that a first attempt works.
- Three were adjusted after the draw to match how `sigrok` frames the signal. `ook` gained a stop bit. `ir_rc6` got a longer gap between frames. `em4305` kept its 125 kHz wire timing, but the decoder's timing options were changed because its default limit cuts long runs of ones.
- 88 of the 111 installed decoders were ruled out before the draw, with a reason for each. Two were excluded because their CRCs are wider than V2 supports.

[Full report and how to check the draw](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/GAUNTLET_REPORT.md) · [Raw results](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/results.json) · [Exclusions](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/pool_manifest.json)

## Interactive demo: Signal Lab

<!-- SIGNAL_LAB_V2_SLOT -->
Signal Lab runs the `60198ea` RTL in a browser through WebAssembly. That build [matches native simulation for 42,061 clocks with 0 mismatches](docs/v2-evidence/TESTS.md#webassembly-build). It has three one-click demos:

- **Probe & Clone Mystery Chip** learns a hidden random device through the pins and gives you its Verilog.
- **Catch a Wrong Reply** breaks the switch from the example above and halts on the exact compare clock, 643.
- **Verified Protocols** runs 195 live sessions: 128 I2C addresses, 64 SPI sessions at 10 MHz including chip-select aborts, and 3 UART rates.

The Verilog and waveform downloads come from your own run. Everything on the page is simulation, and the devices and bus partners are software models.

To use the V2 page, clone the repository and open `docs/arena/index.html`. It works offline. The [currently published site](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) still runs the earlier V3 chip.

## Physical hardware bench (Tang Nano 20K, in progress)

**No hardware result exists yet.** The planned bench:

| Part | Role |
|---|---|
| Tang Nano 20K FPGA | Runs the `60198ea` RTL |
| Raspberry Pi Pico, first | Host: loads tables, services FIFOs |
| Raspberry Pi Pico, second | Target device |
| AT24C256 and W25Q32 | Real 3.3 V I2C EEPROM and SPI flash |
| 24 MHz logic analyzer with `sigrok-cli` | Independent capture and decode |

An FPGA run will test function and real electrical signalling. It cannot confirm the ASIC's timing.

<!-- HARDWARE_BENCH_RESULTS_SLOT -->

## Reproduce it

You need Linux, Git, Python 3.12 or later, a C++17 compiler, [OSS CAD Suite 2026-12-13](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-12-13) on `PATH`, and `sigrok-cli`. On Ubuntu 24.04, `sudo apt-get install g++ python3-venv sigrok-cli libsigrokdecode4` covers the compiler and sigrok.

**Formal proofs, RTL simulation and protocol decoding.** The `git diff` line checks that the source is still the frozen source.

<!-- repro:rtl -->
```sh
git clone --branch v2-clean-silicon https://github.com/Elgoghel/tt-protocol-emulator.git
cd tt-protocol-emulator
git diff --exit-code 60198ea -- src &&
python3 -m venv .venv && . .venv/bin/activate &&
python3 -m pip install -r sim/requirements.txt &&
(cd formal && for t in compact lane_formal live_formal codec_formal period_formal top_formal; do sby -f $t.sby prove || exit 1; done) &&
python3 -m verification.v2_identity &&
python3 -m sim.fastpins &&
python3 -m sim.test_stride &&
python3 -m verification.v2_switch &&
python3 -m verification.v2_decode &&
echo ALL PASS
```

**Routed netlist.** This needs an authenticated [GitHub CLI](https://cli.github.com) to download the hosted layout. It checks the netlist hash, proves it equal to the RTL, then reruns the protocol and switch tests on gates.

<!-- repro:gates -->
```sh
gh run download 51892264762 -R Elgoghel/tt-protocol-emulator -n tt_submission -D build/v2 &&
python3 - <<'PY' &&
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from model.ihp_liberty import BASE, file_for
from verification.routed import functional
net = Path("build/v2/tt_submission/tt_um_transducer_top.v").read_bytes()
assert sha256(net).hexdigest() == "3b495458af1a6f37f91ef8186e8135fcf6b2f049a811b342c4c5e9f29d887fba"
lib = Path("build") / file_for("TT")
lib.write_bytes(urlopen(BASE + lib.name).read())
functional(net, lib)
PY
python3 -m verification.post_pnr &&
python3 -m sim.fastpins build/routed.v &&
python3 -m sim.test_stride build/routed.v &&
python3 -m verification.v2_switch build/routed.v &&
echo ALL PASS
```

The first block took about 2 minutes on a four-core machine and the second about 9. The full regression is `python3 -m pytest -q sim`. It passed 99 of 99 in about 11 minutes. Some of those tests replay archived V3 fixtures.

`python3 verify_submission.py --quick` is the merge check. It compares the source and the hosted layout with the `60198ea` hashes, then checks the signoff record, links and Signal Lab. It needs full Git history, Icarus, Yosys, Verilator, Node and an authenticated `gh`.

## Limitations

**Architecture**

- **No ALU and no general counters.** Small state fits in a table: the gauntlet's SD program runs a 7-bit CRC as a 256-word lane. A 16-bit CRC, a wide checksum or general addition does not fit. The chip has a [few fixed helpers](docs/ARCHITECTURE_V2.md#arithmetic-that-does-exist), including a CRC appended on transmit.
- **State limits.** Each lane has 512 words of SRAM (8 KiB across the four lanes). Shadow mode holds 32 states, because the mismatch witness has 5 state bits. A clone running alone has room for 170 states at 3 words each. Learning stops at 32, because each guess is checked in shadow mode. [How each limit was measured](docs/ARCHITECTURE_V2.md#state-limits)
- **Protocol programs count words, not states.** A state that waits, or looks at more than one bit, costs extra words, and long or variable-length payloads use them quickly.
- **The host is part of the system.** It frames messages, runs the learning algorithm, and must empty and fill eight-byte FIFOs in time.
- **The recorder costs a lane.** It uses one of the four SRAM banks.
- **The shadow input has no internal synchronizer.** The comparator reads `UIO5` [straight from the pad](docs/ARCHITECTURE_V2.md#shadow-comparison), so that a mismatch can halt on the same clock. A device that is not synchronous to the chip's clock needs a two-flip-flop synchronizer on the board or wrapper. That adds about two clocks, so the reply must settle that much earlier. Ordinary lane inputs are already synchronized on chip.

**Evidence**

- **Learning is testing, not proof, on a truly unknown device.** The switch could be checked exhaustively because we had its reference model. The device was simulated, digital and deterministic.
- **The learning comparator looks once per symbol.** While the chip drives its own test sequences, a wrong reply is caught on the exact compare clock, which is the clock the rule fires. A one-clock flip elsewhere in the symbol is missed. Ordinary shadow mode also checks the held level on every clock.
- **10 MHz SPI is a digital result.** The stimulus changes on the 60 MHz clock grid. It gives no analog pad margin.
- **Gate simulation has no delays.** Timing rests on static analysis at three corners with nominal extraction.
- **Magic still reports seven Metal2 markers, and they are false positives.** All seven sit on our own routing, 0.22 to 0.54 µm outside the two left-hand SRAMs. Magic was given only the outline view of the SRAM, so it treats the macro as solid metal. In the real layout the nearest metal is at least 0.275 µm away where the rule needs 0.24 µm, and no Metal2 shape is wide enough to trigger the 0.6 µm rule. KLayout and Precheck run the same two rules on the real layout and find 0 errors. [Marker by marker](docs/v2-evidence/SIGNOFF.md#magic-markers)
- **The power routing over the SRAMs is custom.** The macros are untouched, but the [added stripes and crossbars](librelane_plugin_sram_pdn.py) are not the stock flow.

## From V3 to V2

V3 had a 64-tap delay line and opened gaps in a private copy of the SRAM layout abstract. V2 removes the delay line and uses the SRAM files exactly as shipped. The archived V3 [architecture](docs/history/ARCHITECTURE_V3.md), [programming](docs/history/PROGRAMMING_V3.md), [demonstration](docs/history/DEMONSTRATIONS_V3.md) and [verification](docs/history/VERIFICATION_V3.md) pages, and the [demo video](docs/demo-video-kit/demo_120s.mp4), describe V3. Do not read their numbers as V2 results.

## More

[Architecture](docs/ARCHITECTURE_V2.md) · [Programming V2](docs/V2.md) · [Signoff](docs/v2-evidence/SIGNOFF.md) · [Proofs](docs/v2-evidence/PROOFS.md) · [Tests](docs/v2-evidence/TESTS.md) · [Claim ledger](docs/v2-evidence/CLAIMS.md) · [Datasheet](docs/info.md) · [Pinout](info.yaml)

AI coding agents helped write the RTL, compiler, tests and documentation. Shared mistakes between design and tests are possible, so weigh the independent tools above (sigrok, Yosys, Bitwuzla, KLayout, Precheck) more heavily than our own test counts.

[Apache 2.0](LICENSE)
