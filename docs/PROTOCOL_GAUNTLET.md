# Protocol gauntlet

One continuously running binary per implementation, 26,650,175 clocks each. The RTL and Yosys netlist produced identical scorecards. Run `python -m sim.fastpins` then `python -m sim.test_protocol_gauntlet`. Supply build/core.v to both for the synthesized run. The build uses VERILATOR_ROOT, g++ and functional SRAM. The independent Python decoders inspect post-edge pins and durations. sigrok-cli was unavailable.

| Protocol | Lanes | SRAM per lane /512 | CAM per lane /4 | Frames | Bytes | Peak bit/s | Decode |
|---|---:|---:|---|---:|---:|---:|---|
| UART 8N1 | 1 | 0 | 0 | 16 | 48 | 1000000 | PASS |
| UART parity | 1 | 0 | 0 | 16 | 16 | 1000000 | PASS |
| SPI 0 | 4 | 0 | 2/0/0/0 | 16 | 32 | 30000000 | PASS |
| SPI 3 | 4 | 0 | 2/0/0/0 | 16 | 32 | 30000000 | PASS |
| I2C | 4 | 0 | 2 each | 16 | 32 | 100000 | PASS |
| 1-Wire | 2 | 0 | 2 each | 16 | 128 | 14285 | PASS |
| CAN | 2 | 0 | 0 | 16 | 128 | 1000000 | PASS |
| USB LS | 2 | 0 | 0 | 32 | 160 | 1500000 | PASS |
| 10BASE-T | 1 | 0 | 0 | 16 | 960 | 10000000 | PASS |
| WS2812B | 1 | 0 | 0 | 16 | 48 | 800000 | PASS |
| PS/2 | 4 | 0 | 2 each | 16 | 16 | 15000 | PASS |
| DMX512 | 1 | 0 | 0 | 16 | 648 | 250000 | PASS |
| MIDI | 1 | 0 | 0 | 16 | 48 | 31250 | PASS |
| I2S | 3 | 0 | 0 | 16 | 64 | 3000000 | PASS |
| JTAG | 4 | 0 | 0 | 16 | 128 | 15000000 | PASS |
| NEC | 1 | 0 | 0 | 4 | 16 | 888 | PASS |

Rates denote exercised active wire rates at 60 MHz, excluding programming and host overhead. These are clocked digital transactions driven by a synchronous host. The driver uses RAW streaming for framing and timing, CAM release/drive actions for wired buses and prefix CAM drive for SPI MOSI. No SRAM rows are required by these programs. The single-binary result does not imply sixteen autonomous SRAM state machines or real-time firmware throughput.

* UART uses 60, 120 and 520 clocks per bit. A forced low stop is rejected by the decoder. Polynomial feedback computes received parity on the chip in a separate pass including negative vectors.
* SPI captures simultaneous peer and master data on rising edges. The host supplies the peer stream. I2C uses separate master and slave drive enables, two slave holds per frame and ACK/NACK. The slave callback sets hold time independently. The master polls the resolved clock every 60 cycles and advances only on release. A wired AND resolves both ends. PS/2 exercises both data directions with device clock. 1-Wire uses Read ROM with reset, presence, command, 64 returned bits and hardware CRC-8.
* CAN and USB feed hardware CRC, stuffing and NRZI results into subsequent passes as applicable. CAN includes an ACK from a second lane. USB exercises OUT and DATA0. Ethernet uses hardware Manchester TX and RX with host FCS. Tests cover digital framing, excluding arbitration, analog transceivers and compliance certification.
* DMX includes a full universe, MIDI uses Note On, I2S changes WS one bit early, and JTAG simultaneously drives four lanes including a host-scripted TDO peer. NEC tests the demodulated envelope and reports the fastest repeated data symbol rate rounded down. WS2812B uses 21/42 high clocks and a 300 us reset. Counts exclude deliberate framing faults.
