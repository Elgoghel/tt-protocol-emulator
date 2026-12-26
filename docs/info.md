## How it works

This chip runs wire protocols as timed state tables instead of code. Four lanes share a synchronous 8-bit host bus and a 60 MHz clock. Each lane has a 512×32 IHP SRAM, a timer, two 8-byte FIFOs, TX and RX shift registers, a sticky error bit and four fast CAM entries. An event on a pin or a timer selects one 32-bit word. That word sets the pin, the next deadline and the next state. There is no CPU and no ALU. All tables load after reset.

A lane can also shadow a live device: it predicts each level and stores the first mismatch with its clock, state and event. One SRAM bank can record the pins for 512 clocks around that mismatch. With an external host running the learning algorithm, the chip can probe an unknown digital device, load the learned table as a replacement and monitor the original.

State limits: Each lane has 512 words of SRAM (8 KiB across the four lanes). Shadow mode holds 32 states, because the mismatch witness has 5 state bits. A clone running alone has room for 170 states at 3 words each. Learning stops at 32, because each guess is checked in shadow mode. Protocol programs mix rules of 1, 2, 4 and 16 words.

The layout passed post-route timing checks at 60 MHz. Every protocol result is from simulation of the RTL and the routed netlist. No fabricated chip has been measured.

### Tested programs

| Program | Pins | Tested in simulation |
| --- | --- | --- |
| SPI target | UIO0 MISO, UIO1 MOSI, UIO2 SCLK, UIO3 active-low select | Modes 0 to 3, MSB first, full duplex. Three system clocks per half period (10 MHz). Several bytes per select. An early deselect discards the partial byte. |
| I²C target | UIO0 open-drain SDA drive, tied to UIO1 for sensing. UIO2 SCL | All 128 seven-bit address patterns, reads and writes, repeated START, wrong-address and data NACK. Up to 1.25 MHz. |
| I²C controller | Same as the target | 250 kHz, 400 kHz and 1.25 MHz nominal. Waits for a stretched clock. Stops on NACK. |
| UART | UIO0 TX, UIO1 RX | 4,800 to 1,000,000 baud, both directions at once |

The programs are in compiler/protocols/stride.py. Hold SPI select inactive long enough to pass the two-stage input synchronizer. The host must empty and refill the eight-byte FIFOs in time. An empty SPI transmit FIFO sends ones, and a full receive FIFO sets the error bit.

### Programming the chip

Hold reset low over at least two rising clock edges. Drive ui with a byte, uio[7] with valid and uio[6] with command (1) or payload (0). Each valid rising edge transfers one byte. The high command nibble selects the operation. The low nibble is a broadcast mask for lane commands, one bit per lane. Use one lane for a read. Multi-byte payloads are little endian. A command cancels any unfinished packet.

| Command nibble | Payload | Effect |
| --- | --- | --- |
| 0 | none | Stop all lanes and release data pins. FIFO contents and witnesses clear on the next stopped clock. SRAM retains its image. |
| 1 | none | Run all lanes. Cycle 0 is the first rising edge after GO. |
| 2 | 3 bytes | While stopped, write lane configuration. A zero frame width is ignored. |
| 3 | 6 bytes | While stopped, write a 9-bit address in two bytes then a 32-bit action. The last byte stages the write. The next rising edge commits it. |
| 4 | 1 byte | Push TX on each selected lane when running and ready. A full FIFO ignores a push. |
| 5 | none | Read and consume one valid RX byte. Check valid first. |
| 6 | none | Show live status (60) or latch status for lanes 2 and 3 (64). |
| 7 | 6 bytes | Stopped CAM write. Header bits 8:0 key, 9 valid, 11:10 slot followed by action word. |
| 8 through B | none | Read witness byte 0 through 3. Read before STOP. |
| C | 1 byte | Stopped link config. Bit 0 fast timer, 1 emit on retirement, 5:2 source mask. |
| D8 to DB | 2 bytes | Write control register: index, then value, for lanes 0 to 3. Registers 52 to 59 hold the variable-stride program descriptor. |
| DC to DF | 1 byte | Read control register: index, for lanes 0 to 3. |
| D0 to D7 | 6 bytes | Stopped EQ config. Seed, polynomial and launch budget are 16 bits each. D0 disables, D1 streams, D3 paces. D4 takes only two bytes to set D3 spacing (minimum and default 3 cycles). |
| F | none | F0–F3 clear and arm acquisition on uio 0, 1, 2 or 5. F4 disarms. F8/F9 read period low/high and FA reads lock, idle, harmonic warning, timeout, overrun in bits 4:0. |
| E | none | E0–E7 read little-endian byte pairs for count, seed, current LFSR and cumulative failure count. E8 clears failures while stopped. EC–EF read action bits 22:18 of the last retired rule for lanes 0–3. V2 does not use that field at the pads. |

The output bus holds the last read until another command. Status from bit 7 down is run, any divergence, error 1, error 0, RX valid 1, RX valid 0, TX ready 1, TX ready 0.

Configuration bits 4:0 select start state, 7:5 initial mask, 12:8 frame width (1–31), 13 MSB-first, 14 idle value, 15 idle high impedance, 16 drive enable, 17 shadow, 19:18 input selector (uio 0, 1, 2 or 5), 20 active-low frame select enable, 21 split observation. In split mode the event and sampled level still come from the selected input, while the shadow comparator observes uio[5]. Only the low byte crosses each FIFO. Lane outputs use uio[0], [2], [4], [5] respectively. Keep lane 3 disabled while using the split input. Frame select on uio[3] asserts while an enabled lane is away from its initial state. Divergence IRQ on uio[4] is the OR of the sticky flags when lane 2 is disabled. Lane 2 shadow mode releases this pad.

Rules come in two formats. A CONFIG command selects the fixed format. Setting bit 0 of control register 52 afterwards selects the variable-stride format.

**Fixed format, used for learning and shadow mode.** Address bits 8:4 contain state, bit 3 the synchronized input level and bits 2:0 the event. The action encodes next state [31:27], error [26], pin command [25:23], an unused field [22:18], reload [17:6], datapath operation [5:3] and next event mask [2:0]. See model/transducer_sim.py for the opcode list.

**Variable-stride format, used by the protocol programs.** The action encodes next base [31:23], next stride [22:21], error [20], pin command [19:17], reload [16:6], datapath operation [5:3] and next event mask [2:0]. Stride codes 0 to 3 select 1, 2, 4 or 16 words per state. Clock, data and select inputs can each come from any of UIO0 to UIO5. docs/V2.md lists the descriptor registers.

The glitch event is tied low. EXT_SYNC receives one-cycle retirement tokens, coalesced by source mask.

The input for transition selection passes through two flops. Issue captures this bit with the event and registers the SRAM ports. SRAM reads on the following clock. The action executes two edges after issue. Timers compensate for both cycles. Cold dependent actions need at least three clocks. Fast mode predicts the countdown at 2 and commits at 0. CAM hits execute immediately in either mode. Invalidate stale CAM words explicitly on image change. Two slots retain enabled, synchronized pin edges in arrival order, including their original levels. An edge keeps its eligibility if the retiring action changes the mask. The oldest pending edge wins over timers and fresh edges. A simultaneous dequeue allows another arrival. A third arrival without space sets the sticky lane error and discards the newest edge. Pulses too short for the input synchronizer can still go unseen.

In shadow mode the lane cannot drive its output or select. The separate **synchronous** observation input must meet setup and hold at the compare edge. It has no internal synchronizer, so an asynchronous device needs an external two-flip-flop synchronizer on UIO5. At execution the expected value reflects the new pin command. The comparator continues checking held values until release, except in EQ mode, where lane 1 compares only when a rule retires. A released open-drain 1 is unconstrained. The monitor cannot infer an external output enable from the wire voltage. The first mismatch stores cycle modulo 65536 [31:16], pre-action state [15:11], retiring event or NONE [10:8], expected [7], sampled [6] and six zero bits. In the variable-stride format those five state bits name a 16-word group. Agreement on tested samples is a bounded test, not a proof.

In EQ mode use AUX-only lane 0 with two CAM entries at 7 and 15 to drive the current right-shifting Galois bit. Lane 1 receives that registered symbol on the next edge and compares only at retirement. Use D1 only for all-hot hypotheses, D3 for all-SRAM hypotheses. Keep a synchronous response stable to the compare edge. On first lane 1 mismatch, the next launch is suppressed, so the 1-based step count includes exactly the failing input. STOP clears the step count. The saturating failure counter counts first mismatches across runs. Read snapshots only after completion or a fault.

## How to test

Use a full clone with Python 3.12 or later, OSS CAD Suite and a C++17 compiler.

    python3 -m pip install -r sim/requirements.txt
    python3 -m sim.fastpins
    python3 -m sim.test_stride
    python3 -m verification.v2_switch

The first test drives the SPI, I²C and UART programs through the pins. The second learns, clones and monitors a simulated threshold switch. The Tiny Tapeout gate-level test is a UART loopback. The README has the commands for the formal proofs, protocol decoding and the routed netlist.

## External hardware

A microcontroller must drive the host bus, load the tables and service the FIFOs. Use compatible I/O levels, external pull-ups on open-drain nets and one clock driver. UIO6 and UIO7 are host inputs. The loader in host/rp2040.py steps the clock slowly while loading. It has been tested only against a simulated chip. Clock the final staged SRAM write before GO, and release host valid before starting the run clock. Bit periods are counted in run clocks. Do not connect the SPI output to a second driver.
