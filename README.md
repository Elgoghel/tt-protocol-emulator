# Four programmable lanes for wire protocols

This 60 MHz chip implements protocols with **event-indexed rules**. Each lane uses its current state, a pin level and an event to select an action. Four independent static random-access memories (SRAMs) hold 8 KiB of rules. First-in, first-out byte queues (FIFOs) separate the host from wire timing. A content-addressable memory (CAM) matches four frequent keys per lane in one clock. A passive shadow comparator records the first wrong reply. There is no CPU instruction loop.

## Real lane-engine protocol table

[Lane programs](compiler/protocols/lanes.py) · [Randomized inputs](docs/lanes/cases.json) · [Independent field decodes](docs/lanes/sigrok/) · [Run the checks](VERIFICATION.md)

| Program | What the chip does | Routed waveforms |
|---|---|---|
| UART, 8 data bits, no parity, one stop | Simultaneous serial transmit and independent receive. **9,600 baud chains two 3,125-clock waits** across the 4,095-clock timer limit. 115,200 uses 260 + 261. | [9,600](docs/lanes/uart9600.vcd) · [115,200](docs/lanes/uart115200.vcd) |
| SPI modes 0–3 | A shared clock lane and two FIFO peers exchange bytes. Each reply depends on a queued mask and preceding command bits. | [0](docs/lanes/spi0.vcd) · [1](docs/lanes/spi1.vcd) · [2](docs/lanes/spi2.vcd) · [3](docs/lanes/spi3.vcd) |
| I²C controller | Writes an address and two bytes. A missing acknowledgement on either address or data selects an early STOP. | [100 kHz](docs/lanes/controller100000.vcd) · [400 kHz](docs/lanes/controller400000.vcd) |
| I²C target | Decodes 0x52/write, stretches the acknowledgement (ACK) clock and queues two bytes. Other addresses and reads are rejected. | [100 kHz](docs/lanes/target100000.vcd) · [400 kHz](docs/lanes/target400000.vcd) |
| Concurrent UART + SPI | Lane 3 receives UART while lanes 0–2 exchange SPI. Eight randomized cases match isolated runs. | [Simultaneous traffic](docs/lanes/concurrent.vcd) |

These are digital fixtures with defined timing. The I²C roles use separate external partners. The target holds the clock line (SCL) low to delay the next edge. The controller assumes a fixed clock and cannot wait for arbitrary stretches.

```sh
python verify_submission.py --quick
```

![Four lanes, from input events through the lookup to output actions](docs/lanes/architecture.svg)

## One rule is one 32-bit word

The 9-bit address is `(state << 4) | (input << 3) | event`.

| Bits | Meaning |
|---|---|
| 31–27 | Next state, 0–31 |
| 26 | Set sticky error |
| 25–23 | Pin command, including release and open-drain output |
| 22–18 | Fine timing field |
| 17–6 | Timer reload, 0–4,095 clocks |
| 5–3 | Shift, queue or counter operation |
| 2–0 | Enable timer, pin and auxiliary events respectively, from bit 0 up |

### A complete 9,600-baud transmitter

```python
from compiler.protocols.lanes import Rules, READY, LAST, TICK, AUX
from compiler.protocols.lanes import LOW, HIGH, TX, COUNT, POP, TX_SHIFT

t = Rules()
half = 3125
t.add(0, READY, 1, op=POP)             # Take the next queued byte.
t.add(1, LAST, 2, LOW, half, COUNT)    # Start bit, load count 8.
for event in (TICK, LAST):
    t.add(2, event, 3, delay=half)     # Hold for the second half.
t.add(3, TICK, 2, TX, half, TX_SHIFT)  # Drive low bit, shift, decrement.
t.add(3, LAST, 4, HIGH, half)          # Start stop bit.
t.add(4, LAST, 5, delay=half)
t.add(5, LAST, 0, mask=AUX)            # Listen for another byte.
```

[Programming and timing assumptions](PROGRAMMING.md) · [Architecture and host interface](ARCHITECTURE.md) · [Open Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) (existing release)

## Separate demonstrations

**Fixed Waveform Playback** compiles levels and durations ahead of time in [bursts.py](compiler/protocols/bursts.py). The earlier [USB and Ethernet exercises](docs/history/BENCHMARKS.md) also include a live USB data field with stuffing and error-check bits, and host-framed Manchester coding at 10 Mbit/s. Neither demonstrates a complete physical interface.

## Deviations from stock flow & full transparency

- [sram_abstract.py](sram_abstract.py) opens **32 Metal4 obstruction gaps** in a run-local copy of the SRAM layout abstract (LEF) so power stripes can cross otherwise blocked gaps. The original pin rectangles are unchanged. The [final layout (GDS) geometry audit](docs/lanes/layout.txt) found 17 bridges per SRAM, zero wrong-rail overlaps and no non-power Metal4 inside the checked interiors.
- Magic's abstract-layout rule check was non-fatal. [All 16 markers were reconciled](docs/signoff8/audit.log). Physical KLayout checks, connectivity and layout-versus-schematic checks passed. [Scope and caveats](VERIFICATION.md).
- The placed design contains **15,034 logic gates and 3,832 flip-flops**, plus 5,998 delay cells, 9,214 buffers/inverters, 4,283 constant drivers, 11 antenna cells and four SRAMs. Four experimental Verilog files under [src/experimental](src/experimental/) are excluded from [synthesis](info.yaml).

The 64-tap delay line is simulation-only evidence pending fabrication. A statistical fit to paired probes reached 6.201 ps worst 95th-percentile error at 1,024 shots per threshold per tap with a shared path and known jitter. The largest raw loopback residual was +243 ps. The [roughly 10 ns pad and mux round trip](https://blog.janestreet.com/protocol-emulator-asic-competition/) still matters for external response time. [Assumptions](docs/history/METROLOGY.md).

[Apache 2.0](LICENSE) · [Historical evidence](docs/history/) · [AI use and verification](VERIFICATION.md)
