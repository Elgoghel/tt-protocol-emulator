# V2 architecture

[README](../README.md) · [Programming notes](V2.md) · [Signoff](v2-evidence/SIGNOFF.md) · [Proofs](v2-evidence/PROOFS.md) · [Tests](v2-evidence/TESTS.md)

This page describes commit `60198ea`. The earlier V3 chip is described in the [archived pages](history/ARCHITECTURE_V3.md).

## The idea

A protocol, seen from one pin, is a state machine with deadlines. V2 stores that machine directly. Each lane holds a table in SRAM. An event on a pin or a timer selects one 32-bit word, and that word says what to drive, how long to wait, which events matter next, and where to go. There is no program counter, no register file and no arithmetic unit.

```mermaid
flowchart LR
  pads[UIO pads] --> sync[Two-stage synchronizer]
  sync --> ev[Event and address logic]
  timer[Timer] --> ev
  fifo[8-byte TX and RX FIFOs] <--> act
  ev --> cam[4-entry CAM]
  ev --> sram[512 x 32 SRAM]
  cam --> act[Action decoder]
  sram --> act
  act --> timer
  act --> drive[Pin driver]
  drive --> pads
  act --> cmp[Shadow comparator]
  pads --> cmp
  cmp --> wit[First-mismatch witness]
  cmp --> rec[512-clock recorder in one SRAM bank]
```

The host is an external microcontroller. It loads tables, services FIFOs, runs the learning algorithm and writes the Verilog. The chip runs tables, compares pins and records evidence.

## One rule, clock by clock

| Clock | Cold rule, from SRAM | Hot rule, from the CAM |
|---|---|---|
| n | Event accepted, address formed | Event accepted, action takes effect on this edge |
| n+1 | SRAM samples its registered address | |
| n+2 | Action takes effect | |

Lane inputs pass through two flip-flops first. Two dependent cold rules are at least three clocks apart, which is 50 ns at 60 MHz. A lane has four CAM entries. The [SPI target](../compiler/protocols/stride.py) fits entirely in them, and that is how it keeps up with three clocks per SPI half period.

The latency of a rule is a property of the engine, not of the program. A pin edge that arrives during a lookup waits for it to finish. Two edges can wait. A third raises the lane's sticky error flag, so an overrun is reported and not silently lost.

## What a state costs

A bank has 512 words. In the compact encoding each state chooses how much of the event it looks at.

| Stride | Words per state | Selected by |
|---:|---:|---|
| 0 | 1 | Nothing, one unconditional next step |
| 1 | 2 | One data or match bit |
| 2 | 4 | Data bit and edge direction |
| 3 | 16 | Data bit and full event code |

A state that branches and then waits needs extra words for the wait. Real programs mix strides. Words used by the programs tested here:

| Program | SRAM words | Lanes |
|---|---|---|
| [SPI target, any mode](../compiler/protocols/stride.py) | 4 | 1 |
| [I2C target, read and write](../compiler/protocols/stride.py) | 67 of 512 | 1 |
| [UART, 115,200 baud](../compiler/protocols/stride.py) | 16 transmit, 13 receive | 2 |
| [UART, 4,800 baud](../compiler/protocols/stride.py) | 88 transmit, 74 receive | 2 |

Slow UART costs more words because the reload field is 11 bits, so a long bit period becomes a chain of waits.

## State limits

Each lane has 512 words of SRAM (8 KiB across the four lanes). Shadow mode holds 32 states, because the mismatch witness has 5 state bits. A clone running alone has room for 170 states at 3 words each. Learning stops at 32, because each guess is checked in shadow mode.

| Mode | Limit | What sets it, in [`src/tt_lane.v`](../src/tt_lane.v) |
|---|---|---|
| Any table | 512 words of 32 bits | The table address `base` is 9 bits ([line 92](../src/tt_lane.v#L92)), and so is the lookup key ([line 228](../src/tt_lane.v#L228)) |
| Shadow mode | 32 states | The state number is `base[8:4]`, 5 bits ([line 97](../src/tt_lane.v#L97)). The 16-word format stores 5 next-state bits ([line 327](../src/tt_lane.v#L327)) and the witness stores the same 5 ([line 694](../src/tt_lane.v#L694)) |
| Learned end to end | 32 states | Every guess is loaded in shadow mode before it is accepted |
| Clone running alone | 170 states, 510 words | One word waits for the symbol to settle and a pair branches on its value ([lines 225 to 228](../src/tt_lane.v#L225-L228)). 171 states would need 513 words |

170 is the limit of this three-word clone format and not of the address logic. It is room for a table: nothing larger than 32 states has been learned. An older learner, [`hypothesis_image`](../compiler/lstar_learner.py#L37), reserves one state for startup and stops at 31. The V2 flow does not use it.

All four rows were [run through the pins](v2-evidence/state_limits.py) on the RTL and on the routed netlist. [Output](v2-evidence/TESTS.md#state-limits)

The comparator also works on tables in the variable-stride format. There, five bits name a 16-word group and not a single state.

## Shadow comparison

In shadow mode a lane runs its table but cannot drive its pad. A [proved property](v2-evidence/PROOFS.md) says the output enable stays off. The comparator checks the predicted level against the real pad on the clock the rule takes effect, and by default on every later clock while that level is held. During equivalence queries it checks only when a rule retires.

**The observed level is not synchronized on chip.** It goes from the pad to the comparator with no flip-flop in between ([pad list](../src/rtl/tt_um_transducer_top.v#L9), [monitor select](../src/rtl/tt_um_transducer_top.v#L487), [comparator](../src/tt_lane.v#L589)). With split observation, the mode used for shadowing, that pad is `UIO5`. This is what allows a halt on the compare clock, and it means the reply must meet setup and hold there. An asynchronous device needs an external two-flip-flop synchronizer, and its reply must then settle about two clocks earlier.

The first disagreement does three things:

1. Latches a 32-bit witness holding the clock count, state, event, expected bit and sampled bit. Later mismatches cannot overwrite it. The state field is five bits, the top of the table address. That names the exact state in the 32-state format and a 16-word group in the compact one.
2. During equivalence queries, cancels the next stimulus on that same edge, so the failing input is the last one sent.
3. Triggers the recorder, if a bank is assigned to it.

## Flight recorder

One SRAM bank can be given to the recorder instead of a lane. It stores all pads, two state bits per lane, mismatch flags and a clock byte on every clock. The ring holds 512 clocks. With 64 clocks of post-trigger depth, that is 447 before the mismatch, the mismatch itself, and 64 after. Using it costs a lane.

## From an unknown device to Verilog

1. The host drives queries through the pins and builds a Mealy machine with the L* algorithm.
2. It loads that guess into lane SRAM and shadows the device with random and structured sequences.
3. A mismatch halts on the exact compare clock. The witness gives the counterexample, and learning resumes.
4. When a full round passes, the host loads the table as a working replacement and [writes the same machine as Verilog](../decompiler/recover.py).

For the [threshold switch](../sim/threshold_switch.py) this took 343 queries and four rounds, and produced 14 states and 28 rules. [The Verilog](judge/recovered_switch.v) was then checked exhaustively against the reference at every reachable symbol boundary.

That last step needs a reference model. For a device nobody has a model of, passing every query is strong evidence and not a proof. A state that the queries never reach stays undiscovered.

## Arithmetic that does exist

There is no ALU. There are a few fixed helpers, and it is worth being exact about them:

- A 5-bit bit counter for frames up to 31 bits, and a 12-bit timer.
- One masked byte compare per lane, used for example to reject an I2C byte.
- A transmit CRC step with the fixed polynomial 0x1021. It covers bits the lane drives.
- One [optional serializer](../src/tt_live.v) that appends a CRC of up to 16 bits, with a host-set polynomial, to a payload of up to 127 bits. The host must keep its FIFO fed.

Anything else has to be spelled out as states. That works when the state is small. The [blind gauntlet's SD card program](https://github.com/Elgoghel/tt-protocol-emulator/blob/27900fae67c5cdcb4d1648b83799c34192ca81b1/experiments/blind_gauntlet/GAUNTLET_REPORT.md) runs a 7-bit CRC in one lane, using 256 words, and its S/PDIF program spends a lane counting 192 frames. A 16-bit CRC has 65,536 values and does not fit in 512 words. General addition and long byte counts have the same problem.

## Pins

| Pins | Role |
|---|---|
| `ui[7:0]` | Host byte |
| `uo[7:0]` | Status or reply byte |
| `uio[7:6]` | Host byte valid, command flag |
| `uio[0]`, `[2]`, `[4]`, `[5]` | Outputs of lanes 0 to 3 |
| `uio[1]` | Input only |
| `uio[3]` | Frame select |

`uio[4]` becomes the mismatch interrupt when lane 2 is not driving it. In compact mode any lane can take its clock, data and select from any of `uio[5:0]`. The SPI target uses `uio[0]` for MISO, `[1]` for MOSI, `[2]` for SCLK and `[3]` for chip select. The I2C target drives `uio[0]`, senses SDA on `uio[1]` and takes SCL on `uio[2]`.

## Source

[Top level](../src/rtl/tt_um_transducer_top.v) · [Lane](../src/tt_lane.v) · [Serializer](../src/tt_live.v) · [Codec](../src/tt_codec.v) · [Period estimator](../src/tt_period_estimator.v) · [Flow configuration](../src/config.json)
