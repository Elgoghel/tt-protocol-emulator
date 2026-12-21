## How it works

Four programmable lanes share a synchronous 8-bit host bus. Each has a 512×32 IHP SRAM, two 8-byte FIFOs, independent TX and RX shift registers, a timer, a sticky error bit and a first-mismatch recorder. All tables load after reset. A full image for each lane removes stale entries. Use a pull-up for released wires.

Each lane has four fast CAM entries. Cross-lane retirement tokens link pin events to data actions. One bank can instead hold a 512-clock flight recording. The first mismatch is stored separately. The 60 MHz design passed post-route timing checks on the frozen layout. These examples are simulated.

### Tested edge programs

* SPI modes 0 through 3 use physical active-low select on UIO1, clock on UIO2, MOSI on UIO5 and MISO on UIO0. Each select frames one MSB-first byte. Refill one reply between frames. At least six system clocks per half-period passed digital tests. Allow CS setup and release time. Short frames require reinitialization.
* The edge-driven I²C write target uses address 0x5B. Connect UIO0 and UIO1 to SDA and UIO2 to SCL. Drain RX every eight bytes or sooner. It accepts STOP-separated transactions and NACKs unsupported addresses. It samples actual clock transitions. This program is separate from the older timed 0x52 target.
* The read or write controller uses the same wiring. It waits for external clock release and parks SCL low for host service between bytes. Load only one pending byte. The host must track bus progress. See docs/edge/README.md for frame timing, hold intervals and limitations.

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
| D | 6 bytes | Stopped EQ config. Seed, polynomial and launch budget are 16 bits each. D0 disables, D1 streams, D3 paces. D4 takes only two bytes to set D3 spacing (minimum and default 3 cycles). |
| F | none | F0–F3 clear and arm acquisition on uio 0, 1, 2 or 5. F4 disarms. F8/F9 read period low/high and FA reads lock, idle, harmonic warning, timeout, overrun in bits 4:0. |
| E | none | E0–E7 read little-endian byte pairs for count, seed, current LFSR and cumulative failure count. E8 clears failures while stopped. EC–EF read the last retired tap for lanes 0–3. |

The output bus holds the last read until another command. Status from bit 7 down is run, any divergence, error 1, error 0, RX valid 1, RX valid 0, TX ready 1, TX ready 0.

Configuration bits 4:0 select start state, 7:5 initial mask, 12:8 frame width (1–31), 13 MSB-first, 14 idle value, 15 idle high impedance, 16 drive enable, 17 shadow, 19:18 input selector (uio 0, 1, 2 or 5), 20 active-low frame select enable, 21 split observation. In split mode the event and sampled level still come from the selected input, while the shadow comparator observes uio[5]. Only the low byte crosses each FIFO. Lane outputs use uio[0], [2], [4], [5] respectively. Keep lane 3 disabled while using the split input. Frame select on uio[3] asserts while an enabled lane is away from its initial state. Divergence IRQ on uio[4] is the OR of the sticky flags when lane 2 is disabled. Lane 2 shadow mode releases this pad.

Address bits 8:4 contain state, bit 3 the synchronized input level and bits 2:0 the event. The action encodes next state [31:27], error [26], pin command [25:23], fine timing command [22:18], reload [17:6], datapath operation [5:3] and next event mask [2:0]. See model/transducer_sim.py for the v3.1 opcode list. Lane 0 can select a calibrated 64-tap physical delay path when enabled. It is bypassed for these tests. Glitch is tied low. EXT_SYNC receives one-cycle retirement tokens, coalesced by source mask.

The input for transition selection passes through two flops. Issue captures this bit with the event and registers the SRAM ports. SRAM reads on the following clock. The action executes two edges after issue. Timers compensate for both cycles. Cold dependent actions need at least three clocks. Fast mode predicts the countdown at 2 and commits at 0. CAM hits execute immediately in either mode. Invalidate stale CAM words explicitly on image change. Two sticky slots retain enabled, synchronized pin edges in arrival order, including their original levels. An edge keeps its eligibility if the retiring action changes the mask. The oldest pending edge wins over timers and fresh edges. A simultaneous dequeue allows another arrival. A third arrival without space sets the sticky lane error and discards the newest edge. Pulses too short for the input synchronizer can still go unseen.

In shadow mode the lane cannot drive its output or select. The separate **synchronous** observation input must meet setup and hold at the compare edge. At execution the expected value reflects the new pin command. The comparator continues checking held values until release. A released open-drain 1 is unconstrained. The monitor cannot infer an external output enable from the wire voltage. The first mismatch stores cycle modulo 65536 [31:16], pre-action state [15:11], retiring event or NONE [10:8], expected [7], sampled [6] and six zero bits. Observation of agreement on tested samples is a bounded test.

In EQ mode use AUX-only lane 0 with two CAM entries at 7 and 15 to drive the current right-shifting Galois bit. Lane 1 receives that registered symbol on the next edge and compares only at retirement. Use D1 only for all-hot hypotheses, D3 for all-SRAM hypotheses. Keep a synchronous response stable to the compare edge. On first lane 1 mismatch, the next launch is suppressed, so the 1-based step count includes exactly the failing input. STOP clears the step count. The saturating failure counter counts first mismatches across runs. Read snapshots only after completion or a fault.

## How to test

Use a full clone with Python 3.12, Node, OSS CAD Suite and a C++17 compiler. Run python -m pytest -q sim. The tests compile Verilog and check randomized lane programs. The Tiny Tapeout smoke test exercises UART loopback. Use python -m verification.edge_suite --routed after the routed build described in VERIFICATION.md.

## External hardware

Use compatible I/O levels, external pull-ups for open-drain nets and a single clock driver. UIO6 and UIO7 are host inputs. The demonstration firmware in host/rp2040.py steps the clock slowly while loading. Clock the final staged SRAM write before GO. Release host valid before starting the run clock. Bit periods are specified in run clocks. Do not connect the SPI output to a second driver. The board interface and sub-cycle delay have not been validated on fabricated devices.
