**Development branch · V2 clean silicon**
Read the [V2 implementation and test notes](docs/V2.md) for this branch. The demonstration, routed results and release instructions below describe the [frozen V3 submission](https://github.com/Elgoghel/tt-protocol-emulator/tree/submission-v3-final). The production site continues to serve that release.

# What if you could teach a chip a protocol nobody documented?

We connected a simulated threshold switch to a four-lane programmable ASIC. The host asked questions through the pins. Each time the proposed model gave a wrong answer, the hardware saved the first disagreement. After four rounds, the host loaded **28 learned SRAM rules** into the chip and used it in place of the switch. Both the programmed chip model and recovered Verilog matched **10,000 valid unlocked transactions**. Then we enabled a defect in the original switch. The passive recorder caught it at **clock 643**. The same observations produced [synthesizable Verilog](docs/judge/recovered_switch.v).

[**Watch the two-minute demo**](docs/demo-video-kit/demo_120s.mp4) Â· [**Deviations from Stock Flow**](VERIFICATION.md#deviations-from-stock-flow--full-transparency) Â· [Independent challenge](docs/INDEPENDENT_CHALLENGE_SPEC.md)

The [exhaustive comparison](verification/switch_equivalence.py) establishes **synchronous symbol-level equivalence from reset** across 16 reachable pairs and 28 rules. It checks sampled replies only. [Three fault traces and exact transition counts](VERIFICATION.md#threshold-switch-evidence) show what the chip detected.

![Discovery, replacement and fault detection](docs/demo-video-kit/loop.svg)

[Open the live Verilator-WASM Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) Â· [Inspect the fault trace](docs/judge/trace.csv) Â· [Replay the switch experiment](DEMONSTRATIONS.md) Â· [View the layout](https://elgoghel.github.io/tt-protocol-emulator/)

## Run the live checks

```sh
python verify_submission.py --quick
```

[Install prerequisites and get the frozen archive](VERIFICATION.md). The command reruns the switch experiment and the simultaneous protocols on compiled RTL, compares them with saved routed results and runs a separate gate smoke test. The live lab lets you change a machine and run discovery. It serves the existing release while this branch is under review.

## External clocks on the same silicon

[Pin programs and timing limits](docs/edge/README.md) Â· [RP2040 loading](PROGRAMMING.md#host-stepped-loading) Â· [Datasheet](docs/info.md)

| External interface | Pin-level tests on source and routed models |
|---|---|
| SPI modes 0â€“3 | 160 full-duplex bytes with physical CS, one byte per select. Six ticks per half passed at 60 MHz. Five failed setup. |
| IÂ²C write target | 48 STOP-separated transactions, clock drift from âˆ’50% to +25%, independent jitter and mid-byte pauses. The state budget restricts addresses. |
| IÂ²C controller | Variable writes through 11 bytes and reads through 8, with NACK exit, clock stretching and host service between bytes. |
| UART | Seven rates from 4,800 to 1 Mbaud, queued transmission, overflow, glitches and mismatch tests. |

## What actually branches on the chip?

| Interface | What changes after GO | Evidence |
|---|---|---|
| UART Â· 1 Mbit/s | A falling edge starts reception. The table regenerates each sampled bit on TX while RX continues. | [64 randomized bytes](docs/judge/echo.txt) Â· first eight decoded |
| SPI mode 1 Â· 1.875 MHz | The first eight MOSI bits select a parity-dependent response for the next byte. | [Commands](docs/judge/command.txt) Â· [replies](docs/judge/reply.txt) |
| IÂ²C Â· 1 MHz nominal | Match 0x52/W, stretch the ACK clock, reject writes with bit 7 set. | [64 trials](docs/judge/reactive.json) Â· [six decoded](docs/judge/address.txt) |
| UART + SPI together | UART and SPI execute concurrently across three active lanes, with the fourth configured for input. Both outputs match isolated execution across 46,080 clocks. | [46,080 clocks compared](docs/judge/duplex.vcd) Â· first eight pairs shown |
| Continuous SPI mode 1 | One GO, 128 eight-bit exchanges, 33 with no extra idle clocks. The high nibble selects the low-nibble parity reply. No chip-select recovery. | [Three physical signals](docs/judge/continuous.vcd) Â· [program](verification/continuous_spi.py) |
| Low-speed USB Â· 1.5 Mbit/s | FIFO data determines stuffing, CRC and line bits. The adapter adds framing and differential mapping. | [Signalling decode](docs/phase6/sigrok/usb_ls_protocol.txt) Â· no enumeration or PHY |
| 10BASE-T Â· 10 Mbit/s | Host supplies framing and FCS. Hardware conditions and recovers Manchester symbols. | [Upstream timing](docs/phase6/sigrok/10base_t_timing.txt) Â· [local frame test](sim/test_protocol_gauntlet.py#L74-L88), no analog PHY |

The first five rows use pin inputs with no host writes during a transaction. USB and Ethernet have separate streaming tests. The earlier [scripted benchmarks](docs/history/BENCHMARKS.md) remain available for comparison.

## Earlier lane-engine programs and timing assumptions

[Lane programs](compiler/protocols/lanes.py) Â· [Randomized inputs](docs/lanes/cases.json) Â· [Independent field decodes](docs/lanes/sigrok/) Â· [Run the checks](VERIFICATION.md)

| Program | What the chip does | Routed waveforms |
|---|---|---|
| UART, 8 data bits, no parity, one stop | Simultaneous serial transmit and independent receive. **9,600 baud chains two 3,125-clock waits** across the 4,095-clock timer limit. 115,200 uses 260 + 261. | [9,600](docs/lanes/uart9600.vcd) Â· [115,200](docs/lanes/uart115200.vcd) |
| SPI modes 0â€“3 | A shared clock lane and two FIFO peers exchange bytes. Each reply depends on a queued mask and preceding command bits. | [0](docs/lanes/spi0.vcd) Â· [1](docs/lanes/spi1.vcd) Â· [2](docs/lanes/spi2.vcd) Â· [3](docs/lanes/spi3.vcd) |
| IÂ²C controller | Writes an address and two bytes. A missing acknowledgement on either address or data selects an early STOP. | [100 kHz](docs/lanes/controller100000.vcd) Â· [400 kHz](docs/lanes/controller400000.vcd) |
| IÂ²C target | Decodes 0x52/write, stretches the acknowledgement (ACK) clock and queues two bytes. Other addresses and reads are rejected. | [100 kHz](docs/lanes/target100000.vcd) Â· [400 kHz](docs/lanes/target400000.vcd) |
| Concurrent UART + SPI | Lane 3 receives UART while lanes 0â€“2 exchange SPI. Eight randomized cases match isolated runs. | [Simultaneous traffic](docs/lanes/concurrent.vcd) |

The preceding table describes the original digital fixtures with defined timing. The IÂ²C roles use separate external partners. The target holds the clock line (SCL) low to delay the next edge. The controller assumes a fixed clock and cannot wait for arbitrary stretches.

## Explore

- [Architecture](ARCHITECTURE.md) â€” follow a rule from pin to SRAM to output.
- [Programming](PROGRAMMING.md) â€” build a pulse-pair discriminator in eight words.
- [Demonstrations](DEMONSTRATIONS.md) â€” reproduce the switch, simultaneous traffic and public-randomness challenges.
- [Verification](VERIFICATION.md) â€” inspect the signoff, limitations, AI disclosure and independent checks.
- [Two-minute recording kit](docs/demo-video-kit/README.md) â€” replay the walkthrough.

![Four lanes, from input events through the lookup to output actions](docs/lanes/architecture.svg)

## One rule is one 32-bit word

The 9-bit address is `(state << 4) | (input << 3) | event`.

| Bits | Meaning |
|---|---|
| 31â€“27 | Next state, 0â€“31 |
| 26 | Set sticky error |
| 25â€“23 | Pin command, including release and open-drain output |
| 22â€“18 | Fine timing field |
| 17â€“6 | Timer reload, 0â€“4,095 clocks |
| 5â€“3 | Shift, queue or counter operation |
| 2â€“0 | Enable timer, pin and auxiliary events respectively, from bit 0 up |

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

[Programming and timing assumptions](PROGRAMMING.md) Â· [Architecture and host interface](ARCHITECTURE.md) Â· [Open Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) (existing release)

## Separate demonstrations

**Fixed Waveform Playback** compiles levels and durations ahead of time in [bursts.py](compiler/protocols/bursts.py). The earlier [USB and Ethernet exercises](docs/history/BENCHMARKS.md) also include a live USB data field with stuffing and error-check bits, and host-framed Manchester coding at 10 Mbit/s. Neither demonstrates a complete physical interface.

## Deviations from stock flow & full transparency

- [sram_abstract.py](sram_abstract.py) opens **32 Metal4 obstruction gaps** in a run-local copy of the SRAM layout abstract (LEF) so power stripes can cross otherwise blocked gaps. The original pin rectangles are unchanged. The [final layout (GDS) geometry audit](docs/lanes/layout.txt) found 17 bridges per SRAM, zero wrong-rail overlaps and no non-power Metal4 inside the checked interiors.
- Magic's abstract-layout rule check was non-fatal. [All 16 markers were reconciled](docs/signoff8/audit.log). Physical KLayout checks, connectivity and layout-versus-schematic checks passed. [Scope and caveats](VERIFICATION.md).
- The placed design contains **15,034 logic gates and 3,832 flip-flops**, plus 5,998 delay cells, 9,214 buffers/inverters, 4,283 constant drivers, 11 antenna cells and four SRAMs. Four experimental Verilog files under [src/experimental](src/experimental/) are excluded from [synthesis](info.yaml).

The IHP SG13CMOS5L design passed [60 MHz post-route checks](VERIFICATION.md#default-branch-rebuild). Physical timing on fabricated silicon remains unmeasured.

[Apache 2.0](LICENSE) Â· [Metadata and pinout](info.yaml) Â· [Competition](https://blog.janestreet.com/protocol-emulator-asic-competition/)
