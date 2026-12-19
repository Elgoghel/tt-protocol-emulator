# Decoder coverage on frozen routed pins

**42 local passes. Upstream sigrok was unavailable.** No third-party decoder result is claimed. The [routed transcript](signoff8/matrix.txt) records four iterations, including host cases and preloaded programs. The run used one Verilator process for 13,408,108 clocks. The table lists unique exercises, including format variants. Nominal rates are per second unless a time unit is given. SRAM counts refer to stored vectors or transition words. Some host-driven cases use CAM entries even with no waveform SRAM.

## Cross-check

From the repository root, run `bash scripts/verify_sigrok.sh` on a system with sigrok-cli and libsigrokdecode. The script probes decoder availability and writes annotations under `build/sigrok/`. It is an unvalidated recipe. Review the decoded data against the known patterns before reporting a pass. Missing decoders, empty output, unsupported channel names or short captures are inconclusive. A protected field alone can be too short for a full-frame decoder.

Each [VCD](waves/) has a 1 ps timescale. Timestamps round accumulated 60 MHz clocks once at each boundary. The 45 [digests](signoff8/vcd.json) use LF line endings. The extra files are [resolved SDA and SCL](waves/i2c_bus.vcd), [resolved 1-Wire](waves/onewire_bus.vcd) and a [USB token field](waves/usb_token.vcd). The SPI response VCD includes the input clock in L1 alongside the one response output. SWD uses separate ownership signals and the exported DIO level resolves the contributors.

## Local oracle

[Existing decoders](../verification/decoders/analyze.py) and [field decoders](../verification/decoders/fields.py) check pad-derived values and symbol durations against known transactions. The [test driver](../sim/test_protocol_gauntlet_35.py) also checks drive enables, computes CRC residues over destuffed bits and samples the CAM reply. The [supplementary driver](../verification/field_examples.py) adds paired local transmit fields and resolved buses. A local assertion on a selected field establishes only that field. For example SD SPI covers CMD0, while USB LS covers NRZI protected data and a separate token. The Ethernet row is digital Manchester signaling. These runs do not exercise external analog interfaces, complete stacks, every bus error or interoperability with a purchased peripheral.

| Exercise and trace | Mode | Lanes | SRAM | CAM | Nominal rate | Local |
|---|---|---:|---:|---|---:|---|
| [UART 8N1](waves/uart_8n1.vcd) | Autonomous burst | 1 | 80 | 0 | 1000000 | PASS |
| [SPI 0](waves/spi_0.vcd) | Autonomous burst | 4 | 72 | 0 | 10000000 | PASS |
| [SPI 3](waves/spi_3.vcd) | Host-framed | 4 | 0 | 2/0/0/0 | 30000000 | PASS |
| [I2C](waves/i2c.vcd) | Autonomous burst | 4 | 118 | 0 | 100000 | PASS |
| [1-Wire](waves/1_wire.vcd) | Autonomous burst | 2 | 212 | 0 | 14285 | PASS |
| [10BASE-T](waves/10base_t.vcd) | Host-framed | 1 | 0 | 0 | 10000000 | PASS |
| [WS2812B](waves/ws2812b.vcd) | Autonomous burst | 1 | 97 | 0 | 800000 | PASS |
| [PS/2](waves/ps_2.vcd) | Host-framed | 4 | 0 | 2 each | 15000 | PASS |
| [DMX512](waves/dmx512.vcd) | Host-framed | 1 | 0 | 0 | 250000 | PASS |
| [MIDI](waves/midi.vcd) | Host-framed | 1 | 0 | 0 | 31250 | PASS |
| [I2S](waves/i2s.vcd) | Host-framed | 3 | 0 | 0 | 3000000 | PASS |
| [JTAG](waves/jtag.vcd) | Autonomous burst | 4 | 86 | 0 | 10000000 | PASS |
| [NEC](waves/nec.vcd) | Host-framed | 1 | 0 | 0 | 888 | PASS |
| [UART 8E1](waves/uart_8e1.vcd) | Autonomous burst | 1 | 44 | 0 | 1000000 | PASS |
| [UART 8O1](waves/uart_8o1.vcd) | Autonomous burst | 1 | 44 | 0 | 1000000 | PASS |
| [UART 9-bit](waves/uart_9_bit.vcd) | Autonomous burst | 1 | 44 | 0 | 1000000 | PASS |
| [LIN 2.1](waves/lin_2_1.vcd) | Autonomous burst | 1 | 72 | 0 | 20000 | PASS |
| [Modbus RTU](waves/modbus_rtu.vcd) | Autonomous burst | 1 | 90 | 0 | 100000 | PASS |
| [RS-485 DE turnaround](waves/rs_485_de_turnaround.vcd) | Autonomous burst | 2 | 42 | 0 | 100000 | PASS |
| [SPI 1](waves/spi_1.vcd) | Autonomous burst | 3 | 19 | 0 | 5000000 | PASS |
| [SPI 2](waves/spi_2.vcd) | Autonomous burst | 3 | 19 | 0 | 5000000 | PASS |
| [Dual SPI data](waves/dual_spi_data.vcd) | Autonomous burst | 3 | 32 | 0 | 5000000 | PASS |
| [Microwire write](waves/microwire_write.vcd) | Autonomous burst | 3 | 52 | 0 | 1000000 | PASS |
| [TDM audio](waves/tdm_audio.vcd) | Autonomous burst | 3 | 64 | 0 | 5000000 | PASS |
| [MDIO Clause 22](waves/mdio_clause_22.vcd) | Autonomous burst | 2 | 128 | 0 | 2500000 | PASS |
| [APA102](waves/apa102.vcd) | Autonomous burst | 2 | 192 | 0 | 5000000 | PASS |
| [SD SPI CMD0](waves/sd_spi_cmd0.vcd) | Autonomous burst | 3 | 272 | 0 | 400000 | PASS |
| [DShot150](waves/dshot150.vcd) | Autonomous burst | 1 | 33 | 0 | 150000 | PASS |
| [DShot300](waves/dshot300.vcd) | Autonomous burst | 1 | 33 | 0 | 300000 | PASS |
| [DHT11](waves/dht11.vcd) | Autonomous burst | 1 | 83 | 0 | 26/70 us | PASS |
| [DHT22](waves/dht22.vcd) | Autonomous burst | 1 | 83 | 0 | 26/70 us | PASS |
| [RC5](waves/rc5.vcd) | Autonomous burst | 1 | 28 | 0 | 889 us half | PASS |
| [Wiegand 26](waves/wiegand_26.vcd) | Autonomous burst | 2 | 52 | 0 | 1000 | PASS |
| [MFM channel bits](waves/mfm_channel_bits.vcd) | Autonomous burst | 1 | 64 | 0 | 500000 | PASS |
| [Biphase mark](waves/biphase_mark.vcd) | Autonomous burst | 1 | 64 | 0 | 500000 | PASS |
| [HDLC](waves/hdlc.vcd) | Autonomous burst | 1 | 84 | 0 | 1000000 | PASS |
| [SMBus PEC](waves/smbus_pec.vcd) | Autonomous burst | 4 | 77 | 0 | 100000 | PASS |
| [SWD turnaround](waves/swd_turnaround.vcd) | Autonomous burst | 3 | 96 | 0 | 5000000 | PASS |
| [CAN 2.0A](waves/can_2_0a.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1000000 | PASS |
| [CAN 2.0B](waves/can_2_0b.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1000000 | PASS |
| [USB LS](waves/usb_ls.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1500000 | PASS |
| [15 MHz SPI response](waves/15_mhz_spi_response.vcd) | CAM 1-cycle reactive | 1 | 4 | 4 | 15000000 | PASS |
