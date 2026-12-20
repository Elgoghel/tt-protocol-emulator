# Decoder coverage on frozen routed pins

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

[Ubuntu decode job](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50555369088/job/155993484320) · [Decoder settings](../phase6/sigrok/coverage.json) · [Tool versions](../phase6/sigrok/version.txt) · [All transcripts](../phase6/sigrok)

The Ubuntu runner used sigrok-cli 0.7.2, libsigrok 0.5.2 and libsigrokdecode 0.5.3. All 45 VCDs passed interval comparisons on 80 channels. The 39 field views include 36 primary exercises and three supplemental captures. Six primary exercises have only timing checks upstream. Each also has a separate local functional oracle.

## Reproduction

Run `bash scripts/verify_sigrok.sh` on Ubuntu with sigrok-cli and libsigrokdecode4. The [adapter](../../verification/upstream.py) checks the digest of each file, reconstructs samples at 60 MHz from integer-picosecond timestamps and feeds the channel bytes to sigrok-cli. The binary input avoids a one-trillion-sample-per-second expansion. Each transcript starts with the exact decoder command and exit code. The script checks the sample indices on both the instantaneous and averaging annotations. A constant channel, or one edge alone, cannot yield an interval. It rejects errors, empty decodes, unexpected timing and field mismatches.

## What the decoders see

- The timing decoder sees the original transitions. Separate field adapters supply idle levels and framing context when the exported segment starts or ends on a symbol boundary. Added fixture intervals supply no evidence about the chip.
- I²C, SMBus, PS/2 and 1-Wire combine open-drain contributors. PS/2 repeats the captured word across an idle gap to flush the decoder. An initial resolved 1-Wire file was flat because the exporter compared unused high bits. This run uses the corrected low two bits and checks the original contributor view separately.
- SPI modes use their actual phase and polarity. The 15 MHz case includes an external clock. Microwire and SD CMD0 use SPI field decodes. TDM frame sync is translated from the first bit to one cycle before it for the upstream decoder. The data bits are unchanged. I²S checks the left channel available in the short record.
- LIN and DMX break intervals are checked locally and omitted from UART payload decoding. DHT uses a modeled request preamble. CAN contains a protected field through the CRC. Recessive idle following the field is supplied by the adapter. It is not evidence of hardware ACK or arbitration.
- USB uses a synthesized complementary pair, initial transition and SE0 tail around the captured NRZI field. The checks cover bit and stuff-bit annotations. Electrical D+/D− behavior is outside this experiment.
- The installed upstream collection had no corresponding complete decoder for the 10BASE-T, DShot150, DShot300, MFM, biphase mark or HDLC fixtures. The timing comparison on these records establishes edge placement only.

## Upstream transcripts

| Capture | Interval check, first channel | Field check |
|---|---|---|
| [10base_t](../waves/10base_t.vcd) | [PASS](../phase6/sigrok/10base_t_timing.txt) | Timing only |
| [15_mhz_spi_response](../waves/15_mhz_spi_response.vcd) | [PASS](../phase6/sigrok/15_mhz_spi_response_timing.txt) | [spi](../phase6/sigrok/15_mhz_spi_response_protocol.txt) |
| [1_wire](../waves/1_wire.vcd) | [PASS](../phase6/sigrok/1_wire_timing.txt) | [onewire_link](../phase6/sigrok/1_wire_protocol.txt) |
| [apa102](../waves/apa102.vcd) | [PASS](../phase6/sigrok/apa102_timing.txt) | [spi](../phase6/sigrok/apa102_protocol.txt) |
| [biphase_mark](../waves/biphase_mark.vcd) | [PASS](../phase6/sigrok/biphase_mark_timing.txt) | Timing only |
| [can_2_0a](../waves/can_2_0a.vcd) | [PASS](../phase6/sigrok/can_2_0a_timing.txt) | [can](../phase6/sigrok/can_2_0a_protocol.txt) |
| [can_2_0b](../waves/can_2_0b.vcd) | [PASS](../phase6/sigrok/can_2_0b_timing.txt) | [can](../phase6/sigrok/can_2_0b_protocol.txt) |
| [dht11](../waves/dht11.vcd) | [PASS](../phase6/sigrok/dht11_timing.txt) | [am230x](../phase6/sigrok/dht11_protocol.txt) |
| [dht22](../waves/dht22.vcd) | [PASS](../phase6/sigrok/dht22_timing.txt) | [am230x](../phase6/sigrok/dht22_protocol.txt) |
| [dmx512](../waves/dmx512.vcd) | [PASS](../phase6/sigrok/dmx512_timing.txt) | [uart](../phase6/sigrok/dmx512_protocol.txt) |
| [dshot150](../waves/dshot150.vcd) | [PASS](../phase6/sigrok/dshot150_timing.txt) | Timing only |
| [dshot300](../waves/dshot300.vcd) | [PASS](../phase6/sigrok/dshot300_timing.txt) | Timing only |
| [dual_spi_data](../waves/dual_spi_data.vcd) | [PASS](../phase6/sigrok/dual_spi_data_timing.txt) | [spi](../phase6/sigrok/dual_spi_data_protocol.txt) |
| [hdlc](../waves/hdlc.vcd) | [PASS](../phase6/sigrok/hdlc_timing.txt) | Timing only |
| [i2c](../waves/i2c.vcd) | [PASS](../phase6/sigrok/i2c_timing.txt) | [i2c](../phase6/sigrok/i2c_protocol.txt) |
| [i2c_bus](../waves/i2c_bus.vcd) | [PASS](../phase6/sigrok/i2c_bus_timing.txt) | [i2c](../phase6/sigrok/i2c_bus_protocol.txt) |
| [i2s](../waves/i2s.vcd) | [PASS](../phase6/sigrok/i2s_timing.txt) | [i2s](../phase6/sigrok/i2s_protocol.txt) |
| [jtag](../waves/jtag.vcd) | [PASS](../phase6/sigrok/jtag_timing.txt) | [jtag](../phase6/sigrok/jtag_protocol.txt) |
| [lin_2_1](../waves/lin_2_1.vcd) | [PASS](../phase6/sigrok/lin_2_1_timing.txt) | [uart](../phase6/sigrok/lin_2_1_protocol.txt) |
| [mdio_clause_22](../waves/mdio_clause_22.vcd) | [PASS](../phase6/sigrok/mdio_clause_22_timing.txt) | [mdio](../phase6/sigrok/mdio_clause_22_protocol.txt) |
| [mfm_channel_bits](../waves/mfm_channel_bits.vcd) | [PASS](../phase6/sigrok/mfm_channel_bits_timing.txt) | Timing only |
| [microwire_write](../waves/microwire_write.vcd) | [PASS](../phase6/sigrok/microwire_write_timing.txt) | [spi](../phase6/sigrok/microwire_write_protocol.txt) |
| [midi](../waves/midi.vcd) | [PASS](../phase6/sigrok/midi_timing.txt) | [uart](../phase6/sigrok/midi_protocol.txt) |
| [modbus_rtu](../waves/modbus_rtu.vcd) | [PASS](../phase6/sigrok/modbus_rtu_timing.txt) | [uart](../phase6/sigrok/modbus_rtu_protocol.txt) |
| [nec](../waves/nec.vcd) | [PASS](../phase6/sigrok/nec_timing.txt) | [ir_nec](../phase6/sigrok/nec_protocol.txt) |
| [onewire_bus](../waves/onewire_bus.vcd) | [PASS](../phase6/sigrok/onewire_bus_timing.txt) | [onewire_link](../phase6/sigrok/onewire_bus_protocol.txt) |
| [ps_2](../waves/ps_2.vcd) | [PASS](../phase6/sigrok/ps_2_timing.txt) | [ps2](../phase6/sigrok/ps_2_protocol.txt) |
| [rc5](../waves/rc5.vcd) | [PASS](../phase6/sigrok/rc5_timing.txt) | [ir_rc5](../phase6/sigrok/rc5_protocol.txt) |
| [rs_485_de_turnaround](../waves/rs_485_de_turnaround.vcd) | [PASS](../phase6/sigrok/rs_485_de_turnaround_timing.txt) | [uart](../phase6/sigrok/rs_485_de_turnaround_protocol.txt) |
| [sd_spi_cmd0](../waves/sd_spi_cmd0.vcd) | [PASS](../phase6/sigrok/sd_spi_cmd0_timing.txt) | [spi](../phase6/sigrok/sd_spi_cmd0_protocol.txt) |
| [smbus_pec](../waves/smbus_pec.vcd) | [PASS](../phase6/sigrok/smbus_pec_timing.txt) | [i2c](../phase6/sigrok/smbus_pec_protocol.txt) |
| [spi_0](../waves/spi_0.vcd) | [PASS](../phase6/sigrok/spi_0_timing.txt) | [spi](../phase6/sigrok/spi_0_protocol.txt) |
| [spi_1](../waves/spi_1.vcd) | [PASS](../phase6/sigrok/spi_1_timing.txt) | [spi](../phase6/sigrok/spi_1_protocol.txt) |
| [spi_2](../waves/spi_2.vcd) | [PASS](../phase6/sigrok/spi_2_timing.txt) | [spi](../phase6/sigrok/spi_2_protocol.txt) |
| [spi_3](../waves/spi_3.vcd) | [PASS](../phase6/sigrok/spi_3_timing.txt) | [spi](../phase6/sigrok/spi_3_protocol.txt) |
| [swd_turnaround](../waves/swd_turnaround.vcd) | [PASS](../phase6/sigrok/swd_turnaround_timing.txt) | [swd](../phase6/sigrok/swd_turnaround_protocol.txt) |
| [tdm_audio](../waves/tdm_audio.vcd) | [PASS](../phase6/sigrok/tdm_audio_timing.txt) | [tdm_audio](../phase6/sigrok/tdm_audio_protocol.txt) |
| [uart_8e1](../waves/uart_8e1.vcd) | [PASS](../phase6/sigrok/uart_8e1_timing.txt) | [uart](../phase6/sigrok/uart_8e1_protocol.txt) |
| [uart_8n1](../waves/uart_8n1.vcd) | [PASS](../phase6/sigrok/uart_8n1_timing.txt) | [uart](../phase6/sigrok/uart_8n1_protocol.txt) |
| [uart_8o1](../waves/uart_8o1.vcd) | [PASS](../phase6/sigrok/uart_8o1_timing.txt) | [uart](../phase6/sigrok/uart_8o1_protocol.txt) |
| [uart_9_bit](../waves/uart_9_bit.vcd) | [PASS](../phase6/sigrok/uart_9_bit_timing.txt) | [uart](../phase6/sigrok/uart_9_bit_protocol.txt) |
| [usb_ls](../waves/usb_ls.vcd) | [PASS](../phase6/sigrok/usb_ls_timing.txt) | [usb_signalling](../phase6/sigrok/usb_ls_protocol.txt) |
| [usb_token](../waves/usb_token.vcd) | [PASS](../phase6/sigrok/usb_token_timing.txt) | [usb_signalling](../phase6/sigrok/usb_token_protocol.txt) |
| [wiegand_26](../waves/wiegand_26.vcd) | [PASS](../phase6/sigrok/wiegand_26_timing.txt) | [wiegand](../phase6/sigrok/wiegand_26_protocol.txt) |
| [ws2812b](../waves/ws2812b.vcd) | [PASS](../phase6/sigrok/ws2812b_timing.txt) | [rgb_led_ws281x](../phase6/sigrok/ws2812b_protocol.txt) |

Each [VCD](../waves) has a 1 ps timescale. Timestamps round accumulated 60 MHz clocks once at each boundary. The 45 [digests](../signoff8/vcd.json) use LF line endings. The extra files are [resolved SDA and SCL](../waves/i2c_bus.vcd), [resolved 1-Wire](../waves/onewire_bus.vcd) and a [USB token field](../waves/usb_token.vcd). The SPI response VCD includes the input clock in L1 alongside the one response output. SWD uses separate ownership signals and the exported DIO level resolves the contributors.

## Local oracle

[Existing decoders](../../verification/decoders/analyze.py) and [field decoders](../../verification/decoders/fields.py) check pad-derived values and symbol durations against known transactions. The [test driver](../../sim/test_protocol_gauntlet_35.py) also checks drive enables, computes CRC residues over destuffed bits and samples the CAM reply. The [supplementary driver](../../verification/field_examples.py) adds paired local transmit fields and resolved buses. A local assertion on a selected field establishes only that field. For example SD SPI covers CMD0, while USB LS covers NRZI protected data and a separate token. The Ethernet row is digital Manchester signaling. These runs do not exercise external analog interfaces, complete stacks, every bus error or interoperability with a purchased peripheral.

| Exercise and trace | Mode | Lanes | SRAM | CAM | Nominal rate | Local |
|---|---|---:|---:|---|---:|---|
| [UART 8N1](../waves/uart_8n1.vcd) | Fixed Waveform Playback | 1 | 80 | 0 | 1000000 | PASS |
| [SPI 0](../waves/spi_0.vcd) | Fixed Waveform Playback | 4 | 72 | 0 | 10000000 | PASS |
| [SPI 3](../waves/spi_3.vcd) | Host-framed | 4 | 0 | 2/0/0/0 | 30000000 | PASS |
| [I2C](../waves/i2c.vcd) | Fixed Waveform Playback | 4 | 118 | 0 | 100000 | PASS |
| [1-Wire](../waves/1_wire.vcd) | Fixed Waveform Playback | 2 | 212 | 0 | 14285 | PASS |
| [10BASE-T](../waves/10base_t.vcd) | Host-framed | 1 | 0 | 0 | 10000000 | PASS |
| [WS2812B](../waves/ws2812b.vcd) | Fixed Waveform Playback | 1 | 97 | 0 | 800000 | PASS |
| [PS/2](../waves/ps_2.vcd) | Host-framed | 4 | 0 | 2 each | 15000 | PASS |
| [DMX512](../waves/dmx512.vcd) | Host-framed | 1 | 0 | 0 | 250000 | PASS |
| [MIDI](../waves/midi.vcd) | Host-framed | 1 | 0 | 0 | 31250 | PASS |
| [I2S](../waves/i2s.vcd) | Host-framed | 3 | 0 | 0 | 3000000 | PASS |
| [JTAG](../waves/jtag.vcd) | Fixed Waveform Playback | 4 | 86 | 0 | 10000000 | PASS |
| [NEC](../waves/nec.vcd) | Host-framed | 1 | 0 | 0 | 888 | PASS |
| [UART 8E1](../waves/uart_8e1.vcd) | Fixed Waveform Playback | 1 | 44 | 0 | 1000000 | PASS |
| [UART 8O1](../waves/uart_8o1.vcd) | Fixed Waveform Playback | 1 | 44 | 0 | 1000000 | PASS |
| [UART 9-bit](../waves/uart_9_bit.vcd) | Fixed Waveform Playback | 1 | 44 | 0 | 1000000 | PASS |
| [LIN 2.1](../waves/lin_2_1.vcd) | Fixed Waveform Playback | 1 | 72 | 0 | 20000 | PASS |
| [Modbus RTU](../waves/modbus_rtu.vcd) | Fixed Waveform Playback | 1 | 90 | 0 | 100000 | PASS |
| [RS-485 DE turnaround](../waves/rs_485_de_turnaround.vcd) | Fixed Waveform Playback | 2 | 42 | 0 | 100000 | PASS |
| [SPI 1](../waves/spi_1.vcd) | Fixed Waveform Playback | 3 | 19 | 0 | 5000000 | PASS |
| [SPI 2](../waves/spi_2.vcd) | Fixed Waveform Playback | 3 | 19 | 0 | 5000000 | PASS |
| [Dual SPI data](../waves/dual_spi_data.vcd) | Fixed Waveform Playback | 3 | 32 | 0 | 5000000 | PASS |
| [Microwire write](../waves/microwire_write.vcd) | Fixed Waveform Playback | 3 | 52 | 0 | 1000000 | PASS |
| [TDM audio](../waves/tdm_audio.vcd) | Fixed Waveform Playback | 3 | 64 | 0 | 5000000 | PASS |
| [MDIO Clause 22](../waves/mdio_clause_22.vcd) | Fixed Waveform Playback | 2 | 128 | 0 | 2500000 | PASS |
| [APA102](../waves/apa102.vcd) | Fixed Waveform Playback | 2 | 192 | 0 | 5000000 | PASS |
| [SD SPI CMD0](../waves/sd_spi_cmd0.vcd) | Fixed Waveform Playback | 3 | 272 | 0 | 400000 | PASS |
| [DShot150](../waves/dshot150.vcd) | Fixed Waveform Playback | 1 | 33 | 0 | 150000 | PASS |
| [DShot300](../waves/dshot300.vcd) | Fixed Waveform Playback | 1 | 33 | 0 | 300000 | PASS |
| [DHT11](../waves/dht11.vcd) | Fixed Waveform Playback | 1 | 83 | 0 | 26/70 us | PASS |
| [DHT22](../waves/dht22.vcd) | Fixed Waveform Playback | 1 | 83 | 0 | 26/70 us | PASS |
| [RC5](../waves/rc5.vcd) | Fixed Waveform Playback | 1 | 28 | 0 | 889 us half | PASS |
| [Wiegand 26](../waves/wiegand_26.vcd) | Fixed Waveform Playback | 2 | 52 | 0 | 1000 | PASS |
| [MFM channel bits](../waves/mfm_channel_bits.vcd) | Fixed Waveform Playback | 1 | 64 | 0 | 500000 | PASS |
| [Biphase mark](../waves/biphase_mark.vcd) | Fixed Waveform Playback | 1 | 64 | 0 | 500000 | PASS |
| [HDLC](../waves/hdlc.vcd) | Fixed Waveform Playback | 1 | 84 | 0 | 1000000 | PASS |
| [SMBus PEC](../waves/smbus_pec.vcd) | Fixed Waveform Playback | 4 | 77 | 0 | 100000 | PASS |
| [SWD turnaround](../waves/swd_turnaround.vcd) | Fixed Waveform Playback | 3 | 96 | 0 | 5000000 | PASS |
| [CAN 2.0A](../waves/can_2_0a.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1000000 | PASS |
| [CAN 2.0B](../waves/can_2_0b.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1000000 | PASS |
| [USB LS](../waves/usb_ls.vcd) | Live FIFO protected field | 1 | 0 | 0 | 1500000 | PASS |
| [15 MHz SPI response](../waves/15_mhz_spi_response.vcd) | CAM 1-cycle reactive | 1 | 4 | 4 | 15000000 | PASS |
