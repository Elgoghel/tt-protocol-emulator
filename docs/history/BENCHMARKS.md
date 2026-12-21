## Competition Benchmark Coverage

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

[Jane Street's brief](https://blog.janestreet.com/protocol-emulator-asic-competition/) names three core protocols and two stretch goals. These are five individual captures from [42 routed exercises and 45 VCDs](SIGROK_VERIFICATION.md). Clocks count the recorded waveform at 60 MHz, excluding programming, initialization and repeats. The [duration records](../signoff8/waves.json) and VCD end times agree.

| Program | Rate | Routed clocks | VCD | Upstream sigrok-cli and scope |
|---|---:|---:|---|---|
| [UART 8N1](../../compiler/protocols/bursts.py#L30-L32) | 1 Mbit/s | 4,800 | [TX](../waves/uart_8n1.vcd) | [Field decode](../phase6/sigrok/uart_8n1_protocol.txt) · eight autonomous bytes |
| [SPI mode 0](../../compiler/protocols/bursts.py#L33-L37) | 10 MHz | 216 | [Four wires](../waves/spi_0.vcd) | [Field decode](../phase6/sigrok/spi_0_protocol.txt) · scripted MOSI and MISO under chip select |
| [I²C](../../compiler/protocols/bursts.py#L38-L46) | 100 kbit/s | 24,806 | [Open drain](../waves/i2c.vcd) | [Field decode](../phase6/sigrok/i2c_protocol.txt) · resolved lines, two writes to 0x52 with ACK |
| [Low-speed USB](../../sim/test_protocol_gauntlet_35.py#L145-L149) | 1.5 Mbit/s | 2,320 | [Data field](../waves/usb_ls.vcd) | [Signalling bits](../phase6/sigrok/usb_ls_protocol.txt) · live FIFO, stuffing and CRC. Adapter supplies differential mapping and framing. No enumeration or PHY test |
| [10BASE-T](../../sim/test_protocol_gauntlet.py#L74-L88) | 10 Mbit/s | 3,456 | [Manchester](../waves/10base_t.vcd) | [Timing only](../phase6/sigrok/10base_t_timing.txt) · local TX/RX check covers preamble, SFD, 60 bytes and FCS. Host supplies framing. No analog PHY test |
