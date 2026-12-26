# External clocks on the frozen lanes

> **Archived V3 material.** This page describes the earlier V3 chip, not the submitted V2 chip. For V2 read the [README](../../README.md).

[Compiler](../../compiler/protocols/edge_clock.py) · [Pin harness](../../sim/attack2.py) · [Stretch partner](../../sim/stretch_bus.py) · [Expected frames](cases.json) · [MicroPython loader](../../host/rp2040.py)

All results here are 60 MHz digital simulations. The same external stimulus runs against native Verilator builds of the source and the frozen functional gate netlist. Both regenerate the committed VCDs. The tests do not measure board propagation, asynchronous setup/hold margins, metastability or rise times. Speeds are limits of these programs and sample conventions.

## External edges and limits

Use an isolated bus. Each input has a two-flop synchronizer. Number the first tick that sees the changed pad as 0. At tick 2 the relay hits its two-entry content-addressable memory and emits a token. At tick 3 the consumer issues its rule. SRAM retires it at tick 5. A sample at tick 6 has one full tick of setup. A sample at tick 5 can coincide with a changed output. Both builds exercise this failure and the first passing integer spacing.

This gives **six clocks per half, 12 per period, 5 MHz** at 50% duty under the simulation contract. For unequal halves keep each half at least six clocks. A 6 MHz symmetric stimulus failed setup. This is not a global silicon maximum. Tokens have no queue and can be lost while the destination is busy. The two-entry edge queue applies to pin edges. FIFO-ready outranks an external token when the auxiliary mask is enabled.

## SPI target

Wire UIO1 to active-low CS, UIO2 to SCLK, UIO5 to MOSI and UIO0 to MISO. Use one eight-bit MSB-first transfer per CS assertion. Set SCLK to the selected idle polarity before GO. Lane 1 relays both clock edges. Lane 0 pops one transmit byte and updates MISO. Lane 3 gates the receive stream using CS, and lane 2 shifts MOSI. Its FIFO push occurs on CS release. No fixture-only CS annotation is used.

- Queue a **single** reply with command 0x41 and one byte while CS is high. Wait at least eight ticks after the payload. An extra queued byte would preempt clock tokens. Replies in this test are independently randomized FIFO bytes. The previous [continuous program](../../verification/continuous_spi.py) instead computes a parity response.
- Assert CS for eight ticks before the first edge. The controller launches on the opposite edge to sampling. Keep MOSI stable through the sampling edge and at least the next two ticks. For CPHA 0, present the first bit before the first edge.
- After edge 16, hold the final clock level for its normal half-period plus six ticks before deselection. MISO releases four ticks after CS rises. Wait nine ticks before reading lane 2 with 0x54. Provide the next reply during deselection. Tested CS-high intervals include host access and deliberately introduced idle SCLK edges.
- No STOP or GO occurs between transfers. CS gates real traffic and idle clocks are ignored. There is no buffering for several replies under one CS. A short or overlong frame can desynchronize the receive token count. Reset the program after malformed framing. This is not a zero-gap multi-byte CS stream.

[Mode 0](cs0.vcd) · [Mode 1](cs1.vcd) · [Mode 2](cs2.vcd) · [Mode 3](cs3.vcd). Forty frames per mode, 160 random full-duplex exchanges. Both lanes are checked at the pins or by FIFO readback. The upstream decoder checks each direction and the CS-delimited transfer annotation.

## I²C target

Connect UIO0 and UIO1 to resolved SDA and UIO2 to external SCL. Use pull-ups. Only UIO0 sinks SDA. The default write address is **0x5B**. This is a separate program from the timed 0x52 demonstration. No timer derives a bit position from START. A START arms the detector, SCL edges shift data and drive or release ACK, and STOP re-arms it. Unsupported addresses and reads receive NACK. The optional reject-high policy NACKs a data byte whose top bit is one. Stop on NACK. Drain lane 0 via 0x51 between transactions. There are eight RX slots. A ninth unserviced byte can be acknowledged but discarded with sticky overflow.

This encoding uses 32 states. Two track idle or rejected traffic, eight sample address bits, sixteen receive data and two handle ACK. The last four share address falling edges by held SDA value. The two ACK states also have spare high-level entries. START and the write bit require two zero-level slots. Consequently only seven-bit addresses with five or six ones fit. The compiler rejects 0x52 in this edge program. Keep SDA steady for four ticks from the falling edge before changing it. Use STOP-separated writes. No target read, arbitration, target stretching or general repeated-START guarantee is claimed here.

The harness runs 12 consecutive transactions per capture after one GO. It checks SDA before ACK rise and throughout the high phase, the RX queue, error status and re-arming. The rate multiplier cycles through 0.50, 0.75, 1.00 and 1.25. Each half independently varies by about one sixth and the first data byte gets an additional 1,831-clock low pause. The drift percentages apply to the nominal frequency before jitter and pauses.

| Base | Frequency settings | Accept all data | Reject bit 7 high |
|---|---|---|---|
| 100 kHz | 50–125 kHz | [capture](target1000000.vcd) | [capture](target1000001.vcd) |
| 400 kHz | 200–500 kHz | [capture](target4000000.vcd) | [capture](target4000001.vcd) |

The additional six-tick and five-tick boundary runs use fixed spacing without the pause. The six-tick run is a digital stress test, not a claim of I²C electrical compliance.

## Stretch-aware controller

Tie UIO0 and UIO1 to SDA. UIO2 drives and observes open-drain SCL. Lane 2 emits a token on the actual SCL edge. Both bus lanes wait on release until a rising token arrives, including during STOP. A permanently low partner will stall the controller. The test holds SCL low beyond the nominal release by 97 ticks during a data bit, 33 during ACK, and across the nominal STOP release. An external release is sampled at the next clock. Without a stretch the loopback model can add one clock to the programmed high interval.

1. Select a write or read program before GO. Broadcast 0x43 and the address byte including the matching R/W bit to lanes 0 and 1. Address NACK or write-data NACK sets a sticky error and generates STOP.
2. On a successful write ACK, the controller holds SCL low. Wait at least 24 ticks after its falling edge. Broadcast the next data byte with 0x43 or send 0x48 plus zero to lane 3 to finish.
3. On a read the first byte starts automatically. After bit eight falls, wait at least 24 ticks, read lane 0 with 0x51, then broadcast a dummy zero via 0x43 to ACK and continue. A lane 3 end token (0x48 plus zero) selects NACK and STOP.
4. Never preload the next byte while the controller is waiting for SCL. The host must observe bus progress. This is a byte-serviced controller. It does not autonomously stream a preloaded FIFO.

[250 kHz writes](master2500000.vcd) · [reads](master2500001.vcd) · [400 kHz writes](master4000000.vcd) · [reads](master4000001.vcd) · [1.25 MHz writes](master12500000.vcd) · [reads](master12500001.vcd). The 24-clock nominal half-period is the tested compiler floor. Actual bus speed is lower with feedback, waits and stretching. Each rate exercises successful 1, 3, 8 and 11 byte writes, 1, 3 and 8 byte reads, address rejections in both directions and rejection of the second data byte. Use separate external partners for the two roles.

## Parametric timing and UART

The sparse interface calls the same Table assembler used for named programs. UART periods round to the nearest whole 60 MHz clock and split long waits into pieces of at most 4,095 clocks. Excess states raise CompileError. SPI clock generation and I²C rates quantize half-periods independently. The stretch-aware controller requires 24–4,095 nominal clocks per half.

Each link carries six random independent TX/RX pairs. [4,800](uart4800.vcd) · [9,600](uart9600.vcd) · [19,200](uart19200.vcd) · [38,400](uart38400.vcd) · [57,600](uart57600.vcd) · [115,200](uart115200.vcd) · [1 Mbaud](uart1000000.vcd).

At 115,200 baud the [torture test](../../sim/edge.py) checks 25 eight-byte receive blocks at 501, 510, 521, 530 and 541 clocks per bit. The alternating 00/FF negative controls fail data or framing at 480 and 560. These are sampled points. Four 12-frame overflow tests retain the first eight bytes and set the error bit. Pulses of 1, 2, 4, 20 and 252 clocks are ignored. A 268-clock low followed by long idle can look like a valid FF. With just three idle bit periods after that long pulse, the regression shows a framing error and loss of the first byte. A separate six-byte queued TX burst checks every stop bit.
