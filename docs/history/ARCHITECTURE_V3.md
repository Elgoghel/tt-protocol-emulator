# Architecture (V3 archive)

> **Archived. This page describes V3, not the submitted chip.** V3 is commit [`704be7c`](https://github.com/Elgoghel/tt-protocol-emulator/tree/704be7c4e6e6fdb9c7cd73d45d78031918fe0388). For V2 (`60198ea`) read the [README](../../README.md), [architecture](../ARCHITECTURE_V2.md), [programming notes](../V2.md) and [signoff](../v2-evidence/SIGNOFF.md). Do not read any number below as a V2 result. Links to files that changed since V3 point at the V3 commit.

[Overview](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/README.md) · [Write a program](PROGRAMMING_V3.md) · [Frozen RTL](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/rtl/tt_um_transducer_top.v)

![Four event engines and the shared host interface](../demo-video-kit/architecture.svg)

## What runs where

The host owns the L* observation table, query selection, compilation and Verilog export. The ASIC schedules pin actions, evaluates rules, compares responses and records a discrepancy. A host can replace programs after reset. The [top module](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/rtl/tt_um_transducer_top.v) exposes one synchronous byte interface and four bidirectional lane outputs.

| Port | Function |
|---|---|
| clk, rst_n, ena | 60 MHz system clock, active-low reset, Tiny Tapeout enable. Hold reset for at least two rising edges. |
| ui[7:0] | Host byte, or sample data and strobes during stream conditioning |
| uo[7:0] | Reply or status. Normal status from high to low gives RUN, any divergence, errors 1:0, RX-valid 1:0, TX-ready 1:0. |
| uio[7:6] | Byte valid, command qualifier. A valid low qualifier selects payload. |
| uio[5:0] | Lane 3, lane 2 or divergence IRQ, active-low frame select, lane 1, input-only, lane 0. Input selectors 0–3 read pads 0, 1, 2, 5. |

Issue STOP (0x00), configure (0x20 OR lane mask, three bytes), write actions (0x30 OR mask, two address bytes then four data bytes, little endian) and GO (0x10). Only write tables while stopped. Initialize all reachable keys. A new command cancels any partial packet. See the [base host protocol](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/docs/info.md), [extended CSRs](SLICE6_HOST.md) and [final pinout](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/info.yaml). Early references to a reserved timing field describe a previous revision.

## A lane is a timed Mealy machine

Each of four single-port banks holds 512 × 32 bits, or 2 KiB. Total capacity is 8 KiB. Each lane also has its own 8-byte RX and TX queues. The SRAM address is `(state << 4) | (level << 3) | event`. Input and event are captured together. The event mask selects timer (1), pin (2) or auxiliary (4) events. Two pending edge slots absorb transitions during a lookup. Overflow is an error.

| Action bits | Interpretation |
|---|---|
| 31–27, 26 | Next state, sticky error request |
| 25–23 | Hold, low, high, TX, release, toggle, CRC or open-drain TX |
| 22–18, 17–6 | Fine-command field and 12-bit timer reload |
| 5–3, 2–0 | Datapath operation and next event mask |

A normal miss issues at n, samples the registered SRAM inputs at n+1 and retires at n+2. A matching key in the four-entry CAM can retire immediately. A linked lane can consume the retirement token. Bank 0 also supports a timed vector sequencer. That is a different execution path from the input-dependent rules in the [concurrent test](../../verification/reactive.py).

## Worked trace · the last high-gain conversion

![Nine consecutive samples from the recorder](../demo-video-kit/trigger.svg)

The last command starts at clock 640. The oracle compares only on retirement. The following reconstruction combines the [recorder words](../judge/trace.csv), programmed rules and witness. The recorder exposes two low state bits per lane, so the full state comes from the witness.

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

**Streaming.** Bank 0 CSRs 47–51 control the [two-entry serializer FIFO](LIVE_FIELDS.md), bit period, payload, status and loopback. It handles selected protected fields. Host framing and FIFO service still matter. The lane codec separately supports NRZI, Manchester, stuffing and CRC operations.

**Fine timing.** [Lane 0 timing logic](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/tt_subcycle_chain.v) selects among 64 TX taps. A matched reference and sampler support calibration. The five-bit rule field contributes to the timing command alongside control settings. The six extracted TX curves cover rise and fall at FF, TT and SS. The switch experiment uses clocked replies and functional gates. It makes no use of fractional-delay measurements.

## Architecture

[Rule format and diagram](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/README.md) · [Write a program](PROGRAMMING_V3.md) · [Source files and pinout](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/info.yaml)

## From pin to action

Each [lane](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/tt_lane.v) has 32 states, a synchronized input, a 12-bit countdown timer, a bit counter, separate shift registers and two eight-byte queues. An event selects one of 512 actions. Four lanes can retire unrelated actions on the same clock. The host has a single command port.

| Event code | Meaning | Mask |
|---|---|---|
| 0 | No event | — |
| 1 / 5 | Timer deadline with bits remaining / count zero | 1 |
| 2 / 3 | Sampled rising / falling edge | 2 |
| 4 | Transmit queue has a byte | 4 |
| 6 | Fault input, tied low in this top | 4 |
| 7 | Synchronization token from another lane or internal stimulus | 4 |

The oldest queued edge wins, followed by a new edge, the timer and auxiliary events. A normal lookup issues at clock n, reaches the registered memory pins at n+1 and retires at n+2. Two pending-edge slots buffer changes during a lookup. Overflow sets an error. Reload timing is measured from issue. A dependent table miss cannot retire in less than three clocks. The per-lane four-key associative cache can bypass the lookup. The new lane examples leave that cache empty.

The [host](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/rtl/tt_um_transducer_top.v) writes tables while stopped. At reset or STOP each lane returns to its configured state, releases its pad and clears its queues. SRAM has no automatic initialization. Write every reachable rule before GO. Each lane owns one 512 × 32 bank. Using a bank for trace or vector memory displaces the corresponding table.

## Host and pads

| Pins | Role |
|---|---|
| clk, rst_n, ena | 60 MHz clock, active-low reset and Tiny Tapeout enable |
| ui[7:0] | Host byte, or conditioning data and strobes during streaming |
| uo[7:0] | Reply after read commands. Otherwise RUN, any divergence, errors 1:0, RX-valid 1:0 and TX-ready 1:0, high to low |
| uio[7:6] | Valid and command qualifier. With valid high, qualifier low sends a payload byte. |
| uio[5:0] | Lane 3, lane 2 or divergence interrupt, active-low frame select, lane 1, input-only, lane 0 |

Input selectors 0, 1, 2 and 3 read UIO0, UIO1, UIO2 and UIO5 respectively. Lane 2 drives UIO4, which is not a selectable input. The SPI bench therefore connects UIO4 back to UIO1. [Base commands](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/docs/info.md) and [extended control registers](SLICE6_HOST.md) give the wire encoding. The [edge programs](../edge/README.md) instead use a physical select input on UIO1.

## Shadow mode and special paths

In shadow mode the predicted value is compared with an observed pad while the lane output is disabled. The first mismatch latches the cycle, state, event and two bits in a 32-bit witness. A separate circular recording bank stores pads, low state bits, mismatch flags, tokens and clock bytes. At a post-trigger depth of 64 the ring contains 447 earlier clocks, the trigger and 64 later clocks.

Bank 0 can instead sequence **Fixed Waveform Playback** or use the [two-entry protected-field serializer](LIVE_FIELDS.md). The latter inserts check and stuffing bits while consuming host data. Neither path implements the [new lane programs](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/compiler/protocols/lanes.py). The [64-tap output path](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/src/tt_subcycle_chain.v) is a separate lane 0 actuator. These serial programs use whole clocks only.
