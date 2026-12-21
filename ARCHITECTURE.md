# Architecture

[Overview](README.md) · [Write a program](PROGRAMMING.md) · [Frozen RTL](src/rtl/tt_um_transducer_top.v)

![Four event engines and the shared host interface](docs/demo-video-kit/architecture.svg)

## What runs where

The host owns the L* observation table, query selection, compilation and Verilog export. The ASIC schedules pin actions, evaluates rules, compares responses and records a discrepancy. A host can replace programs after reset. The [top module](src/rtl/tt_um_transducer_top.v) exposes one synchronous byte interface and four bidirectional lane outputs.

| Port | Function |
|---|---|
| clk, rst_n, ena | 60 MHz system clock, active-low reset, Tiny Tapeout enable. Hold reset for at least two rising edges. |
| ui[7:0] | Host byte, or sample data and strobes during stream conditioning |
| uo[7:0] | Reply or status. Normal status from high to low gives RUN, any divergence, errors 1:0, RX-valid 1:0, TX-ready 1:0. |
| uio[7:6] | Byte valid, command qualifier. A valid low qualifier selects payload. |
| uio[5:0] | Lane 3, lane 2 or divergence IRQ, active-low frame select, lane 1, input-only, lane 0. Input selectors 0–3 read pads 0, 1, 2, 5. |

Issue STOP (0x00), configure (0x20 OR lane mask, three bytes), write actions (0x30 OR mask, two address bytes then four data bytes, little endian) and GO (0x10). Only write tables while stopped. Initialize all reachable keys. A new command cancels any partial packet. See the [base host protocol](docs/info.md), [extended CSRs](docs/archive/SLICE6_HOST.md) and [final pinout](info.yaml). Early references to a reserved timing field describe a previous revision.

## A lane is a timed Mealy machine

Each of four single-port banks holds 512 × 32 bits, or 2 KiB. Total capacity is 8 KiB. Each lane also has its own 8-byte RX and TX queues. The SRAM address is `(state << 4) | (level << 3) | event`. Input and event are captured together. The event mask selects timer (1), pin (2) or auxiliary (4) events. Two pending edge slots absorb transitions during a lookup. Overflow is an error.

| Action bits | Interpretation |
|---|---|
| 31–27, 26 | Next state, sticky error request |
| 25–23 | Hold, low, high, TX, release, toggle, CRC or open-drain TX |
| 22–18, 17–6 | Fine-command field and 12-bit timer reload |
| 5–3, 2–0 | Datapath operation and next event mask |

A normal miss issues at n, samples the registered SRAM inputs at n+1 and retires at n+2. A matching key in the four-entry CAM can retire immediately. A linked lane can consume the retirement token. Bank 0 also supports a timed vector sequencer. That is a different execution path from the input-dependent rules in the [concurrent test](verification/reactive.py).

## Worked trace · the last high-gain conversion

![Nine consecutive samples from the recorder](docs/demo-video-kit/trigger.svg)

The last command starts at clock 640. The oracle compares only on retirement. The following reconstruction combines the [recorder words](docs/judge/trace.csv), programmed rules and witness. The recorder exposes two low state bits per lane, so the full state comes from the witness.

| Clock | Trace word | Interpretation |
|---:|---|---|
| 640 | 01040080 | Lane 0 launches bit 1. Lane 1 is in state 13. |
| 641 | 01040181 | Lane 0 token. Lane 1 issues key 223, computed as 13 × 16 + 8 + 7. |
| 642 | 01040082 | Registered SRAM lookup. The reply is still settling. |
| 643 | 01042083 | Expected 1, sampled 0. Mismatch bit 13 marks lane 1. |
| 644 | 01080084 | The mismatch pulse has cleared. The first witness stays latched. |
| 707 | 000800c3 | Final post-trigger sample at depth 64. |

Lane 1 in shadow mode releases its output and compares the split monitor pad UIO5. Bank 3 is dedicated to recording, displacing its lane table. The 32-bit trace word packs input pads, four two-bit states, four mismatch flags, four tokens and the low clock byte. The delayed SRAM write preserves the timestamp. The ring holds 447 earlier samples, the trigger and 64 later ones. The separate witness is `0x02836f80` with cycle, state, event and both bits. Firmware reads it after capture.

## Two special paths

**Streaming.** Bank 0 CSRs 47–51 control the [two-entry serializer FIFO](docs/archive/LIVE_FIELDS.md), bit period, payload, status and loopback. It handles selected protected fields. Host framing and FIFO service still matter. The lane codec separately supports NRZI, Manchester, stuffing and CRC operations.

**Fine timing.** [Lane 0 timing logic](src/tt_subcycle_chain.v) selects among 64 TX taps. A matched reference and sampler support calibration. The five-bit rule field contributes to the timing command alongside control settings. The six extracted TX curves cover rise and fall at FF, TT and SS. The switch experiment uses clocked replies and functional gates. It makes no use of fractional-delay measurements.
