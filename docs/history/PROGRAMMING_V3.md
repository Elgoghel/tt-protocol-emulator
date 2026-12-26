# Program an unfamiliar wire protocol (V3 archive)

> **Archived. This page describes V3, not the submitted chip.** V3 is commit [`704be7c`](https://github.com/Elgoghel/tt-protocol-emulator/tree/704be7c4e6e6fdb9c7cd73d45d78031918fe0388). For V2 (`60198ea`) read the [README](../../README.md), [architecture](../ARCHITECTURE_V2.md), [programming notes](../V2.md) and [signoff](../v2-evidence/SIGNOFF.md). Do not read any number below as a V2 result. Links to files that changed since V3 point at the V3 commit.

[Overview](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/README.md) · [Architecture](ARCHITECTURE_V3.md) · [Runnable source](../../sim/pulse_pair.py)

Suppose a sensor requests service by sending a **short high pulse followed by a long high pulse**. A short pulse lasts 8 clocks and a long one lasts 32. Leave 16 low clocks between them. The sensor needs a latched high acknowledgement after the second falling edge. A lone long pulse or two short pulses must leave the output low.

## 1. Pick the pins and timebase

Use UIO1 as input and lane 0 on UIO0 as the output. At 60 MHz, a tick is about 16.67 ns. A timer threshold of 20 ticks separates 8 from 32 with room for the synchronizer. Begin each test stopped, low and at state 0. Each test starts with GO. Only the input changes while running.

## 2. Turn the rule into a table

Addresses are 16 × state + 8 × level + event. Event 2 is rising, 3 falling and 5 a timer deadline with the bit counter at zero. Mask 2 listens for edges. Mask 3 listens for edges and deadlines. An early falling edge takes the short branch. If the signal remains high, the timer expires first.

| Key | State | Event | Next | Action |
|---:|---:|---|---:|---|
| 10 | 0 | Rise | 1 | Clear output and start 20-clock timer |
| 19 | 1 | Fall | 3 | Remember short |
| 29 | 1 | Deadline high | 2 | Remember long |
| 35 | 2 | Fall | 0 | Reject lone long |
| 58 | 3 | Rise | 4 | Start second timer |
| 67 | 4 | Fall | 0 | Reject two shorts |
| 77 | 4 | Deadline high | 5 | Arm acknowledgement |
| 83 | 5 | Fall | 0 | Drive high |

The last entry uses state 5, level 0, event 3. Its action sets output 1 with pin command 2. The new state is 0 and the next mask is 2. The command persists until another rule changes it.

## 3. Compile and load

From the repository root, print the actual SRAM image.

```sh
python -c "from sim.pulse_pair import program; print({k:hex(v) for k,v in program().items()})"
```

The [program](../../sim/pulse_pair.py) uses these operations. Only eight keys are reachable under the stated pulse contract.

```python
from compiler.runtime import configure, packet, write_word
from sim.pulse_pair import program

setup = packet(0) + configure(1, mask=2, idle=0, source=1)
for address, action in program().items():
    setup += write_word(1, address, action)
```

The first argument to configure and write_word is a bit mask. Value 1 selects lane 0. Send the setup once. Drive the input low for eight clocks, issue GO, then supply the pulse train.

## 4. Exercise both branches

With Python, NumPy and Node on PATH, run the bundled Verilator-WASM model.

```sh
python -m sim.pulse_pair
```

Expected output

```text
[8, 32] => 1
[8, 8] => 0
[32] => 0
8 SRAM entries PASS. Open build/judge/pulse_pair.vcd
```

Open the file with `gtkwave build/judge/pulse_pair.vcd` and add **pulse** and **accept**. The three RUN windows are concatenated with the host setup removed. The first pair falls at clock 64 and the acknowledgement rises at clock 68. Two clocks synchronize the pin and two retire the SRAM action. The second pair uses the same first pulse but a shorter second pulse. Its output stays low.

## 5. Change the contract

Try 12 and 28 in place of 8 and 32 in the test vectors. The same table should work. Then try two long pulses from separate resets. To handle jitter near the threshold, specify what happens on coincident timer and edge events before expanding the tests. Edges take priority. This tutorial omits a maximum gap timeout, so the first short pulse remains remembered indefinitely while RUN stays asserted.

## Programming the lanes

[Architecture](ARCHITECTURE_V3.md) · [Assembler and tables](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/compiler/protocols/lanes.py) · [External-pin testbench](../../sim/lane_bus.py)

## Run and change a program

Use Python and Node.js from the repository root. The command below executes the checked-in Verilator-compiled hardware through WebAssembly, then compares the waveforms with the routed captures.

```sh
python -m verification.lanes
python -m pytest -q sim/test_lane_protocols.py
```

Open `build/lanes/uart9600.vcd` in GTKWave. A VCD is a timestamped list of signal changes. The first transmitted byte is EF hex. The independent receive wire carries 8B. Change the stimulus seed in a disposable test, keeping the table unchanged, and run a single case without comparing against the published seed.

```python
from pathlib import Path
from sim.lane_bus import Wasm, serial

chip = Wasm()
try:
    print(serial(chip, 9600, Path("build/new"), n=8))
finally:
    chip.close()
```

The first four frames remain reproducible when increasing n. Each case has its own deterministic seed. To try a different stream change `random.Random(rate)` in `serial`. A changed seed should fail the archived capture comparison until restored.

## Load the rule image

```python
from compiler.protocols.lanes import uart
from compiler.runtime import packet, configure, write_word

rules = uart(9600)
setup = packet(0) + configure(1, mask=4, idle=1)
for key, action in rules.items():
    setup += write_word(1, key, action)
start = packet(1)
send = packet(4, 1, bytes([0xef]))
```

These lists contain command-flag and byte pairs. For every pair put the byte on UI, set UIO7 and put the flag on UIO6 for one rising edge. Clear UIO7 during ordinary pin traffic. After STOP, send setup, start and send in order. The lane argument is a bit mask. The initial event mask 4 selects auxiliary events, including FIFO ready. For full duplex configure lane 1 for pin edges on UIO1, with its output disabled. The [driver](../../sim/lane_bus.py) keeps receive idle high even while sending host commands.

## Worked example · UART

An asynchronous serial frame here consists of a low start, eight least-significant-bit-first data bits and a high stop. Refer to the [transmit rules](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/README.md#a-complete-9600-baud-transmitter). READY pops the byte. The next action drives the start and loads the bit count. State 2 holds each pin value through the second half. At state 3, TICK drives the low transmit bit, shifts right and decrements. LAST starts the stop interval once the count is zero. A receiver checks the start halfway through, samples eight bits at one-bit intervals and queues the byte only after a high stop.

| Requested rate | Half intervals | Actual rate | Field checks |
|---|---|---|---|
| 9,600 | 3,125 + 3,125 | 9,600 | [TX](../lanes/sigrok/uart9600-tx.txt) · [RX](../lanes/sigrok/uart9600-rx.txt) |
| 115,200 | 260 + 261 | 115,163.15 | [TX](../lanes/sigrok/uart115200-tx.txt) · [RX](../lanes/sigrok/uart115200-rx.txt) |

## Original synchronized SPI and concurrency

SPI uses a serial clock and separate controller-to-peer (MOSI) and peer-to-controller (MISO) data wires. Modes 0–3 correspond to the pairs 00, 01, 10 and 11. The first bit sets idle clock polarity. The second selects first or second edge sampling. Half-periods are 16 clocks, giving 1.875 MHz.

Lane 0 shifts the command, lane 1 drives the clock and lane 2 implements the responder. A controller and clock FIFO push precedes the peer mask push by two ticks. The peer's shorter startup wait aligns them. The first reply bit comes from the mask. Each later one requires both the queued mask bit and the preceding MOSI bit to be high. Thus `reply = mask & (0x80 | (command >> 1))`. Both sides read back the opposite byte from their receive FIFO. The test uses shared start timing and one byte per select. It does not test an independently clocked SPI slave.

For the [concurrent case](../lanes/concurrent.vcd), lane 3 receives an unrelated 115,200-baud frame on UIO5. The test compares every SPI pin sample in the 336-clock active observation interval and the received UART byte with two separate runs. Host framing occurs at transaction boundaries. Trace files join frames with idle gaps and omit host programming and readback.

## Original fixed-period I²C writes

A zero actively sinks a wire. A one releases it for an external pull-up. Both programs assume one address and two data bytes per transaction. The clock half-period is 300 clocks at 100 kHz and 75 at 400 kHz.

- **Controller.** Two synchronized lanes take identical FIFO writes. One shifts SDA data, the other generates SCL. After eight bits they release data and sample the external acknowledgement (ACK). A high sample means no acknowledgement (NACK). Both lanes set their error bits and branch to STOP. The bench tests two successes, an address rejection and a first-data rejection at each speed. It supplies an external, non-stretching peer.
- **Target.** Two lane tables detect START and sample the eight-bit address including direction at the configured rate. A match to 0x52/write sinks SDA and holds SCL for one extra half-period. The external master waits for release. The data lane shifts two bytes into the receive FIFO and acknowledges each. The other two trials per rate reject a different address and the read direction. The target assumes known timing. It does not track arbitrary SCL changes, handle repeated START, implement reads or perform multi-master arbitration.

The two roles run against distinct partners. Do not directly pair this fixed-period controller with a stretching slave. [Decoded addresses, bytes and acknowledgements](../lanes/sigrok/) are checked by [the independent decoder adapter](../../verification/decode_lanes.py).

## Host-stepped loading

Use [the MicroPython driver](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/host/rp2040.py) and [image generator](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/compiler/host_image.py). Choose the correct project on the board and disable its free-running clock before taking ownership of CLK. The host only drives CLK, active-low reset, UI0–7 and UIO7/6. Leave other UIO pins as inputs on the host. Follow the actual carrier pin map.

```sh
python -m compiler.host_image uart uart.bin
```

Copy uart.bin and host/rp2040.py to the board. The symbolic constants below are RP2040 GPIO numbers from your carrier. UI_PINS is a list in bit order, least significant first.

```python
from rp2040 import rp2040
bus = rp2040(CLK, RST_N, UI_PINS, UIO7, UIO6)
with open("uart.bin", "rb") as image:
    bus.load(image)
```

Each record stores a qualifier and a byte. The loader asserts reset for six clocks, stops, clears all 512 addresses in all four banks, loads configuration, clocks the last SRAM commit and issues GO. Every byte gets one rising edge with at least 2 microseconds each of setup, high phase and subsequent low hold. These are conservative software waits, not a measured minimum. Clock pauses extend wall time. After GO the driver parks CLK, UI and both qualifiers low. Hand over to a single run clock without a runt pulse or extra edge. Use an appropriate clock source for run mode. This script does not generate 60 MHz in MicroPython.

The UART image uses 521 run clocks per bit. Other image names are target, spi0 through spi3, read and write. These configure the [edge programs](../edge/README.md). Live FIFO traffic and transaction servicing remain the host's responsibility. The [loader test](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/sim/test_loader.py) maps the actual driver calls to simulated edges and checks both UART directions. No carrier was exercised.
