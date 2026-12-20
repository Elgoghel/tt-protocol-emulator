# Architecture

[Rule format and diagram](README.md) · [Write a program](PROGRAMMING.md) · [Source files and pinout](info.yaml)

## From pin to action

Each [lane](src/tt_lane.v) has 32 states, a synchronized input, a 12-bit countdown timer, a bit counter, separate shift registers and two eight-byte queues. An event selects one of 512 actions. Four lanes can retire unrelated actions on the same clock. The host has a single command port.

| Event code | Meaning | Mask |
|---|---|---|
| 0 | No event | — |
| 1 / 5 | Timer deadline with bits remaining / count zero | 1 |
| 2 / 3 | Sampled rising / falling edge | 2 |
| 4 | Transmit queue has a byte | 4 |
| 6 | Fault input, tied low in this top | 4 |
| 7 | Synchronization token from another lane or internal stimulus | 4 |

The oldest queued edge wins, followed by a new edge, the timer and auxiliary events. A normal lookup issues at clock n, reaches the registered memory pins at n+1 and retires at n+2. Two pending-edge slots buffer changes during a lookup. Overflow sets an error. Reload timing is measured from issue. A dependent table miss cannot retire in less than three clocks. The per-lane four-key associative cache can bypass the lookup. The new lane examples leave that cache empty.

The [host](src/rtl/tt_um_transducer_top.v) writes tables while stopped. At reset or STOP each lane returns to its configured state, releases its pad and clears its queues. SRAM has no automatic initialization. Write every reachable rule before GO. Each lane owns one 512 × 32 bank. Using a bank for trace or vector memory displaces the corresponding table.

## Host and pads

| Pins | Role |
|---|---|
| clk, rst_n, ena | 60 MHz clock, active-low reset and Tiny Tapeout enable |
| ui[7:0] | Host byte, or conditioning data and strobes during streaming |
| uo[7:0] | Reply after read commands. Otherwise RUN, any divergence, errors 1:0, RX-valid 1:0 and TX-ready 1:0, high to low |
| uio[7:6] | Valid and command qualifier. With valid high, qualifier low sends a payload byte. |
| uio[5:0] | Lane 3, lane 2 or divergence interrupt, active-low frame select, lane 1, input-only, lane 0 |

Input selectors 0, 1, 2 and 3 read UIO0, UIO1, UIO2 and UIO5 respectively. Lane 2 drives UIO4, which is not a selectable input. The SPI bench therefore connects UIO4 back to UIO1. [Base commands](docs/info.md) and [extended control registers](docs/history/SLICE6_HOST.md) give the wire encoding. The base notes predate the final timing actuator.

## Shadow mode and special paths

In shadow mode the predicted value is compared with an observed pad while the lane output is disabled. The first mismatch latches the cycle, state, event and two bits in a 32-bit witness. A separate circular recording bank stores pads, low state bits, mismatch flags, tokens and clock bytes. At a post-trigger depth of 64 the ring contains 447 earlier clocks, the trigger and 64 later clocks.

Bank 0 can instead sequence **Fixed Waveform Playback** or use the [two-entry protected-field serializer](docs/history/LIVE_FIELDS.md). The latter inserts check and stuffing bits while consuming host data. Neither path implements the [new lane programs](compiler/protocols/lanes.py). The [64-tap output path](src/tt_subcycle_chain.v) is a separate lane 0 actuator. These serial programs use whole clocks only.
