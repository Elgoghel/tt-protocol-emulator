# Programming the lanes

[Architecture](ARCHITECTURE.md) · [Assembler and tables](compiler/protocols/lanes.py) · [External-pin testbench](sim/lane_bus.py)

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

These lists contain command-flag and byte pairs. For every pair put the byte on UI, set UIO7 and put the flag on UIO6 for one rising edge. Clear UIO7 during ordinary pin traffic. After STOP, send setup, start and send in order. The lane argument is a bit mask. The initial event mask 4 selects auxiliary events, including FIFO ready. For full duplex configure lane 1 for pin edges on UIO1, with its output disabled. The [driver](sim/lane_bus.py) keeps receive idle high even while sending host commands.

## Worked example · UART

An asynchronous serial frame here consists of a low start, eight least-significant-bit-first data bits and a high stop. Refer to the [transmit rules](README.md#a-complete-9600-baud-transmitter). READY pops the byte. The next action drives the start and loads the bit count. State 2 holds each pin value through the second half. At state 3, TICK drives the low transmit bit, shifts right and decrements. LAST starts the stop interval once the count is zero. A receiver checks the start halfway through, samples eight bits at one-bit intervals and queues the byte only after a high stop.

| Requested rate | Half intervals | Actual rate | Field checks |
|---|---|---|---|
| 9,600 | 3,125 + 3,125 | 9,600 | [TX](docs/lanes/sigrok/uart9600-tx.txt) · [RX](docs/lanes/sigrok/uart9600-rx.txt) |
| 115,200 | 260 + 261 | 115,163.15 | [TX](docs/lanes/sigrok/uart115200-tx.txt) · [RX](docs/lanes/sigrok/uart115200-rx.txt) |

## SPI and concurrency

SPI uses a serial clock and separate controller-to-peer (MOSI) and peer-to-controller (MISO) data wires. Modes 0–3 correspond to the pairs 00, 01, 10 and 11. The first bit sets idle clock polarity. The second selects first or second edge sampling. Half-periods are 16 clocks, giving 1.875 MHz.

Lane 0 shifts the command, lane 1 drives the clock and lane 2 implements the responder. A controller and clock FIFO push precedes the peer mask push by two ticks. The peer's shorter startup wait aligns them. The first reply bit comes from the mask. Each later one requires both the queued mask bit and the preceding MOSI bit to be high. Thus `reply = mask & (0x80 | (command >> 1))`. Both sides read back the opposite byte from their receive FIFO. The test uses shared start timing and one byte per select. It does not test an independently clocked SPI slave.

For the [concurrent case](docs/lanes/concurrent.vcd), lane 3 receives an unrelated 115,200-baud frame on UIO5. The test compares every SPI pin sample in the 336-clock active observation interval and the received UART byte with two separate runs. Host framing occurs at transaction boundaries. Trace files join frames with idle gaps and omit host programming and readback.

## I²C writes

A zero actively sinks a wire. A one releases it for an external pull-up. Both programs assume one address and two data bytes per transaction. The clock half-period is 300 clocks at 100 kHz and 75 at 400 kHz.

- **Controller.** Two synchronized lanes take identical FIFO writes. One shifts SDA data, the other generates SCL. After eight bits they release data and sample the external acknowledgement (ACK). A high sample means no acknowledgement (NACK). Both lanes set their error bits and branch to STOP. The bench tests two successes, an address rejection and a first-data rejection at each speed. It supplies an external, non-stretching peer.
- **Target.** Two lane tables detect START and sample the eight-bit address including direction at the configured rate. A match to 0x52/write sinks SDA and holds SCL for one extra half-period. The external master waits for release. The data lane shifts two bytes into the receive FIFO and acknowledges each. The other two trials per rate reject a different address and the read direction. The target assumes known timing. It does not track arbitrary SCL changes, handle repeated START, implement reads or perform multi-master arbitration.

The two roles run against distinct partners. Do not directly pair this fixed-period controller with a stretching slave. [Decoded addresses, bytes and acknowledgements](docs/lanes/sigrok/) are checked by [the independent decoder adapter](verification/decode_lanes.py).
