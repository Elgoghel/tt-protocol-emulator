# Slice 6C routed protocol results

The Arena displays [Run 1](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50176055573) at d4d79bef with functional netlist SHA-256 378b1716d8f4d67761ee06adad5f9d7bf57c7b88a87a6a1951b01da18b2e0847. It is the better of two timing-failing layouts. One slow setup check missed by 105.127 ps. [Run 2](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50192663531) had 38 setup failures. Neither reached hosted Precheck or GL simulation. The table uses local zero-delay routed simulations at a nominal 60 MHz. The additional reactive row is a turnaround benchmark and does not increase the count of distinct protocols. The separate extracted-delay UART and L* tests are documented in [the physical report](SLICE6C_REPORT.md).

| Protocol | Execution | Lanes | SRAM0 /512 | CAM per lane /4 | Traffic | bit/s | Decode |
|---|---|---:|---:|---|---|---:|---|
| UART 8N1 | Autonomous Burst | 1 | 80 | 0 | 8 bytes × 16 | 1,000,000 | PASS |
| SPI 0 | Autonomous Burst | 4 | 72 | 0 | 4 exchanges × 16 | 10,000,000 | PASS |
| I2C | Autonomous Burst | 4 | 118 | 0 | 2 writes × 16 | 100,000 | PASS |
| 1-Wire | Autonomous Burst | 2 | 212 | 0 | Read ROM + CRC × 16 | 14,285 | PASS |
| CAN | Autonomous Burst | 2 | 112–115 | 0 | 8 payload bytes × 16 | 1,000,000 | PASS |
| USB LS | Autonomous Burst | 2 | 133–135 | 0 | OUT + DATA0 × 16 | 1,500,000 | PASS |
| WS2812B | Autonomous Burst | 1 | 97 | 0 | 2 pixels × 16 | 800,000 | PASS |
| JTAG | Autonomous Burst | 4 | 86 | 0 | 32-bit DR scan × 16 | 10,000,000 | PASS |
| UART parity | Host-Framed | 1 | 0 | 0 | 16 frames / 16 B | 1,000,000 | PASS |
| SPI 3 | Host-Framed | 4 | 0 | 2/0/0/0 | 16 frames / 32 B | 30,000,000 | PASS |
| 10BASE-T | Host-Framed | 1 | 0 | 0 | 16 frames / 960 B | 10,000,000 | PASS |
| PS/2 | Host-Framed | 4 | 0 | 2 each | 16 frames / 16 B | 15,000 | PASS |
| DMX512 | Host-Framed | 1 | 0 | 0 | 16 frames / 648 B | 250,000 | PASS |
| MIDI | Host-Framed | 1 | 0 | 0 | 16 frames / 48 B | 31,250 | PASS |
| I2S | Host-Framed | 3 | 0 | 0 | 16 frames / 64 B | 3,000,000 | PASS |
| NEC | Host-Framed | 1 | 0 | 0 | 4 frames / 16 B | 888 | PASS |
| Hot-edge responder | Reactive | 1 | 4 | 4 | 4,096 edges per case | 60,000,000 edges/s | PASS |

## Reactive turnaround control

One lane samples UIO1 through two synchronizer stages and drives UIO0. D0 and D1 in the viewer are stimulus and response. The four slots cover rising and falling events in two alternating states. The same four words are resident in SRAM0 throughout. At one edge per three clocks, the SRAM-only control misses every one of 4,096 one-clock turnaround deadlines. It still returns every correct value two clocks later. With all four slots enabled the response is correct on all 4,096 deadlines. At one edge per clock the CAM also meets 4,096/4,096 deadlines. A toggling input at 60 million edges/s is a 30 MHz square wave. These are digital cycle counts, not physical SPI rates.

Run `python -m sim.test_reactive_cam build/routed.v`. Each case checks the complete output waveform, drive enable and the two-state coverage bitmap. An unexpected control success fails the test.

## What autonomy covers

* In the eight burst cases the host loads one bank with timed data, output enables and control bits. It sends GO once per program. The UI remains zero and both command pins stay low until after the last word. A Python reference predicts every clock. The test checks pin data and output enables across every interval. Banks 1–3 use zero entries. See [the register map](SLICE6_HOST.md).
* The SRAM program itself is the transmit buffer. A tagged sample shifts into an eight-bit receive register. SPI checks the last returned byte. These programs do not refill the legacy FIFOs while running. They play predetermined frames and peer responses. External SCL can pause a running transfer through a two-register synchronizer. Each I2C burst contains two writes, each with an independent wait for the external clock to rise.
* CAN stuffing and CRC-15, USB CRC-5/16, stuffing and NRZI, and the 1-Wire CRC are compiled before GO. The original separate-pass gauntlet exercises the corresponding digital sidecars. The burst test does not claim live on-chip packet assembly, arbitrary peer response parsing, arbitration or analog compliance.
* The three-clock minimum vector duration limits SPI and JTAG to 10 MHz in this mode. SRAM counts vary with stuffing. The JSON evidence includes every run's row count. The independent decoder takes captured levels and durations. The peer fixture on extra lanes supplies SPI return, JTAG TDO, 1-Wire presence/data, CAN ACK and I2C ACK.
* Run `python -m sim.test_bursts build/routed.v` and `python -m sim.test_protocol_gauntlet build/routed.v` after building the fastpins binary. The latter reruns the host-assisted controls for all sixteen.

## Original host-assisted controls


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
