# Programmable protocol emulator

The frozen 60 MHz layout closed with **+279.726 ps setup** and **+142.407 ps hold** at the worst corners. The 64-tap output chain has 378 strictly increasing extracted steps. Four 512 × 32 SRAMs provide 8 KiB. Physical silicon awaits shuttle fabrication. No bench measurements are claimed.

## 30-second review

1. From the evidence checkout, run `python verify_submission.py --quick`. With the cached submission and Liberty file this takes about 11 seconds here. First-time setup requires Python, Yosys, Icarus and Node.js, plus authenticated gh for an uncached GitHub submission artifact.
2. Open [live Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html) or [Signal Lab](docs/arena/index.html) locally in a browser. Change a state transition and run X-Ray. The embedded Verilator-WASM drives the frozen RTL. JavaScript manages L* and the ideal timing illustration. The fallback activates only if the browser has no WebAssembly.
3. In **Routed evidence** inspect **Tap timing** or download one of the ten recovered designs, constraints and minimality certificates.

## Competition Benchmark Coverage

[Jane Street's brief](https://blog.janestreet.com/protocol-emulator-asic-competition/) names three core protocols and two stretch goals. These are five individual captures from [42 routed exercises and 45 VCDs](docs/SIGROK_VERIFICATION.md). Clocks count the recorded waveform at 60 MHz, excluding programming, initialization and repeats. The [duration records](docs/signoff8/waves.json) and VCD end times agree.

| Program | Rate | Routed clocks | VCD | Upstream sigrok-cli and scope |
|---|---:|---:|---|---|
| [UART 8N1](compiler/protocols/bursts.py#L30-L32) | 1 Mbit/s | 4,800 | [TX](docs/waves/uart_8n1.vcd) | [Field decode](docs/phase6/sigrok/uart_8n1_protocol.txt) · eight autonomous bytes |
| [SPI mode 0](compiler/protocols/bursts.py#L33-L37) | 10 MHz | 216 | [Four wires](docs/waves/spi_0.vcd) | [Field decode](docs/phase6/sigrok/spi_0_protocol.txt) · scripted MOSI and MISO under chip select |
| [I²C](compiler/protocols/bursts.py#L38-L46) | 100 kbit/s | 24,806 | [Open drain](docs/waves/i2c.vcd) | [Field decode](docs/phase6/sigrok/i2c_protocol.txt) · resolved lines, two writes to 0x52 with ACK |
| [Low-speed USB](sim/test_protocol_gauntlet_35.py#L145-L149) | 1.5 Mbit/s | 2,320 | [Data field](docs/waves/usb_ls.vcd) | [Signalling bits](docs/phase6/sigrok/usb_ls_protocol.txt) · live FIFO, stuffing and CRC. Adapter supplies differential mapping and framing. No enumeration or PHY test |
| [10BASE-T](sim/test_protocol_gauntlet.py#L74-L88) | 10 Mbit/s | 3,456 | [Manchester](docs/waves/10base_t.vcd) | [Timing only](docs/phase6/sigrok/10base_t_timing.txt) · local TX/RX check covers preamble, SFD, 60 bytes and FCS. Host supplies framing. No analog PHY test |

## AI-Tooling & Verification Disclosure

AI coding agents helped design and implement the RTL, host tools, test fixtures, physical fixes and documentation. Agents also wrote tests, so shared assumptions can survive simulation. OpenROAD, KLayout and Netgen evaluated the routed design. Yosys SAT checked reset and transition equivalence across 3,807 paired flip-flops. Native Verilator and Verilator-WASM agreed on the test vectors. Upstream sigrok-cli checked the fields and intervals listed above. A public drand beacon seeded [Challenge #2](docs/challenge2/README.md) after the generator was committed. These checks cover the stated models and fixtures. Fabricated-device behavior remains unmeasured.

The [8×4 project and pinout](info.yaml) target IHP SG13CMOS5L on TT IHP 27a. See the [host interface](docs/info.md) and [Apache 2.0 license](LICENSE).

## What the timing numbers mean

The 1.8 ns loopback left +18 / +72 ps rising / falling at FF, +128 / +194 ps at TT and +168 / +243 ps at SS. The [three-term budget](docs/METROLOGY.md) separates quantization, edge polarity and the common count / routing contribution. Nominal half steps are ±25 / ±39 / ±64 ps. The polarity gaps are 54 / 66 / 75 ps. The common path terms are +56 / +178.5 / +187.5 ps.

In a paired simulation with known 35–60 ps Gaussian jitter, p95 differential error across nine conditions peaked at **6.201 ps** for 1,024 shots per edge per tap. It peaked at 21.742 ps for 64 shots. This comparison assumes a stable shared path. The eye experiment also assumes an external 1 ns reference interval. The result cannot establish sub-10 ps one-way TX accuracy.

## Evidence

- [Phase 6 audit and run times](docs/PHASE6.md) · [technical paper](docs/TECHNICAL_PAPER.md)
- [Frozen routing and signoff](docs/FINAL_MARATHON_REPORT.md) · [manifest](docs/FROZEN_SILICON_MANIFEST.json) · [formal equivalence](docs/POST_PNR_LEC.md)
- [Signal Lab and sigrok CI](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50555369088) · [45 traces and upstream transcripts](docs/SIGROK_VERIFICATION.md)
- [Quicknet challenge, 20,000 holdouts and ten Verilog exports](docs/RECOVERY.md)
- [Live FIFO control](docs/LIVE_FIELDS.md) · [host commands](docs/SLICE6_HOST.md)

## Earlier experiments

- [Slice 4 learning experiment and formal checks](docs/SLICE4.md)
- [Host bus and pin assignments](docs/info.md)
- [Numerical budget for the proposed 32×8 timing front end](docs/PHYSICS_BUDGET.md)

## Tiny Tapeout template references

- [Read the documentation for project](docs/info.md)

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Set up your Verilog project

1. Add your Verilog files to the `src` folder.
2. Edit the [info.yaml](info.yaml) and update information about your project, paying special attention to the `source_files` and `top_module` properties. If you are upgrading an existing Tiny Tapeout project, check out our [online info.yaml migration tool](https://tinytapeout.github.io/tt-yaml-upgrade-tool/).
3. Edit [docs/info.md](docs/info.md) and add a description of your project.
4. Adapt the testbench to your design. See [test/README.md](test/README.md) for more information.

The GitHub action will automatically build the ASIC files using [LibreLane](https://www.zerotoasiccourse.com/terminology/librelane/).

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
