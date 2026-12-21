# What if you could teach a chip a protocol nobody documented?

We connected a simulated threshold switch to a four-lane programmable ASIC. The host asked questions through the pins. Each time the proposed model gave a wrong answer, the hardware saved the first disagreement. After four rounds, the host loaded **28 learned SRAM rules** into the chip and used it in place of the switch. It matched all **62,000 reply bits**. Then we enabled a defect in the original switch. The passive recorder caught it at **clock 643**. The same observations produced [synthesizable Verilog](docs/judge/recovered_switch.v).

![Discovery, replacement and fault detection](docs/demo-video-kit/loop.svg)

[Open the live Verilator-WASM Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) · [Inspect the fault trace](docs/judge/trace.csv) · [Replay the switch experiment](DEMONSTRATIONS.md) · [View the layout](https://elgoghel.github.io/tt-protocol-emulator/)

## Try it in about ten seconds after setup

```sh
python verify_submission.py --quick
```

[Install prerequisites and get the frozen archive](VERIFICATION.md). The command reruns the switch experiment and the simultaneous protocols on compiled RTL, compares them with saved routed results and runs a separate gate smoke test. The live lab lets you change a machine and run discovery. It serves the existing release while this branch is under review.

## What actually branches on the chip?

| Interface | What changes after GO | Evidence |
|---|---|---|
| UART · 1 Mbit/s | A falling edge starts reception. The table regenerates each sampled bit on TX while RX continues. | [64 randomized bytes](docs/judge/echo.txt) · first eight decoded |
| SPI mode 1 · 1.875 MHz | The first eight MOSI bits select a parity-dependent response for the next byte. | [Commands](docs/judge/command.txt) · [replies](docs/judge/reply.txt) |
| I²C · 1 MHz nominal | Match 0x52/W, stretch the ACK clock, reject writes with bit 7 set. | [64 trials](docs/judge/reactive.json) · [six decoded](docs/judge/address.txt) |
| UART + SPI together | The same program runs on four lanes. Both outputs match isolated runs on every clock. | [46,080 clocks compared](docs/judge/duplex.vcd) · first eight pairs shown |
| Low-speed USB · 1.5 Mbit/s | FIFO data determines stuffing, CRC and line bits. The adapter adds framing and differential mapping. | [Signalling decode](docs/phase6/sigrok/usb_ls_protocol.txt) · no enumeration or PHY |
| 10BASE-T · 10 Mbit/s | Host supplies framing and FCS. Hardware conditions and recovers Manchester symbols. | [Upstream timing](docs/phase6/sigrok/10base_t_timing.txt) · [local frame test](sim/test_protocol_gauntlet.py#L74-L88), no analog PHY |

The first four rows use pin inputs with no host writes during a transaction. USB and Ethernet have separate streaming tests. The earlier [scripted benchmarks](docs/archive/BENCHMARKS.md) remain available for comparison.

## Explore

- [Architecture](ARCHITECTURE.md) — follow a rule from pin to SRAM to output.
- [Programming](PROGRAMMING.md) — build a pulse-pair discriminator in eight words.
- [Demonstrations](DEMONSTRATIONS.md) — reproduce the switch, simultaneous traffic and public-randomness challenges.
- [Verification](VERIFICATION.md) — inspect the signoff, limitations, AI disclosure and independent checks.
- [Two-minute recording kit](docs/demo-video-kit/README.md) — replay the walkthrough.

The IHP SG13CMOS5L layout runs at 60 MHz in post-route analysis. Fabricated silicon awaits shuttle production. A paired simulation reached 6.201 ps worst p95 with 1,024 shots per threshold per tap under [specific assumptions](docs/archive/METROLOGY.md). The largest raw loopback residual was +243 ps.

[Apache 2.0](LICENSE) · [Project metadata and pinout](info.yaml) · [Jane Street competition](https://blog.janestreet.com/protocol-emulator-asic-competition/)
