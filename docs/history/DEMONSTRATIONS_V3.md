# Demonstrations (V3 archive)

> **Archived. This page describes V3, not the submitted chip.** V3 is commit [`704be7c`](https://github.com/Elgoghel/tt-protocol-emulator/tree/704be7c4e6e6fdb9c7cd73d45d78031918fe0388). For V2 (`60198ea`) read the [README](../../README.md), [architecture](../ARCHITECTURE_V2.md), [programming notes](../V2.md) and [signoff](../v2-evidence/SIGNOFF.md). Do not read any number below as a V2 result. Links to files that changed since V3 point at the V3 commit.

[Overview](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/README.md) · [Run checks](VERIFICATION_V3.md) · [Video kit](../demo-video-kit/README.md)

## Can the chip replace an unfamiliar device?

The [reference device](../../sim/threshold_switch.py) is a digital threshold switch with a fixed stimulus between its low- and high-gain thresholds. It was specified separately from the [learner](../../compiler/lstar_learner.py). The learner receives query callbacks. It has no transition table, register reader, unlock prefix or examples. The semantics below let a reviewer audit the result.

**Device contract.** In lock mode, zero is idle. The key is 1011. A wrong continuation enters an absorbing error state until reset. Once unlocked, 00 reads the gain bit, 01 followed by a bit writes gain, 10 arms conversion and a following 1 samples it. Command 11 or an invalid conversion enters error. The defect forces the high-gain conversion low. A plain register read still succeeds.

### Eight steps

1. **Connect.** [The harness](../../verification/switch_demo.py) uses Verilator on the functional routed netlist with SRAM models. It can reset the fixture, see a toggling beacon and observe a reply plus its valid delay. It assumes a synchronous deterministic binary machine, a reset between queries, a clean beacon and one reply per symbol. The chip measures 16 clocks per symbol. Replies become valid after one, two or three clocks. The simulator reports this delay as port timing metadata. There is no separate on-chip valid detector.
2. **Interrogate.** Lane 0 launches a prefix. The bench reads the actual output pins, calls the device port and replays that prefix with timed replies. The transmitter is independent of replies. Membership queries send replies through UIO1 and a synchronized lane 3 mirror on UIO5. The harness asserts agreement with the external device. Hypothesis tests instead use UIO5 as the response input. The learner made **343 membership queries**, four equivalence rounds and 325 comparison trials. An additional 28 transition probes record valid intervals. The candidate sizes were [1](../demo-video-kit/round-1.svg), [8](../demo-video-kit/round-2.svg), [13](../demo-video-kit/round-3.svg) and [14](../demo-video-kit/round-4.svg). Each failed round used the precise prefix and hardware witness. The first was 1011. Random probes and distinguishing suffixes provide finite coverage.
3. **Compile.** For each of 14 states, generate the two EXT_SYNC rules for levels 0 and 1, keyed by 16 × state + 8 × level + 7. Each action selects a new state, drives its reply bit and keeps the auxiliary mask enabled. The [record](../judge/switch.json) includes all 28 words, hypotheses, probes and test inputs.
4. **Swap.** Stop, program lane 1 through the host loader, disable shadow mode and restart. In this pass the original device supplies no data pin to the chip. The testbench uses a separate reference run for scoring. The clone implements the sampled bit contract at clock +3. It does not reproduce every intermediate transition or variable ready delay.
5. **Test.** A separate deterministic PRNG seeded with 89162 generates 2,000 distinct 31-bit transactions, excluding previous queries. Every pin reply agreed across **62,000 symbols**. 52,800 / 62,000 symbols started in the absorbing error state. The [structured test](VERIFICATION_V3.md#threshold-switch-evidence) adds 10,000 valid unlocked transactions, 350 malformed ones and a proof of synchronous symbol-level equivalence from reset.
6. **Plant the fault.** Use 31 idle zeros followed by `1011 011 10 1`. This fills the prehistory, unlocks, writes high gain, arms and reads. The healthy control passes. Repeat with the device fault switch enabled, lane 1 listening without driving, and bank 3 recording.
7. **Catch it.** A single pin batch runs beyond capture with no polling or host trigger. The 41st command starts at 40 × 16 = 640. The first wrong sampled bit occurs at **643**. The sticky witness is `0x02836f80`. The recorder contains clocks 196–707 with the mismatch at zero-based index 447. [Inspect all 512 words](../judge/trace.csv) or [follow the decoded cycle trace](ARCHITECTURE_V3.md).
8. **Recover.** [Verilog](../judge/recovered_switch.v) · [SDC](../judge/recovered_switch.sdc) · [certificate](../judge/recovered_switch.json) · [OpenSTA](../judge/recovered_switch.rpt). All 14 states are reachable and 91 pairs have distinguishing suffixes. Icarus replays every symbol and Yosys synthesizes the model. The SDC assumes symbol stability across the shared response-valid interval of 50–250 ns in a 266.667 ns symbol period. The TT mapped symbol input passes with +50.22 ns min and +15.91 ns max slack. This is an assumed interface budget on the recovered model. Peripheral setup and hold have not been physically measured.

![First mismatch in the recorder](../demo-video-kit/trigger.svg)

## Live branching on four lanes

[Programs and drivers](../../verification/reactive.py) · [All vectors and SRAM rules](../judge/reactive.json) · [Concurrent VCD](../judge/duplex.vcd)

Each transaction begins with GO and a fresh state. A seeded external source chooses the bytes after the tables are assembled. No command, byte or answer is uploaded during RUN. The explicit stimulus seed is 7114. The trace files contain the first eight simultaneous pairs and first six bus trials. The assertions cover all 64 of each.

![UART and SPI waveform from routed pins](../demo-video-kit/duplex.svg)

- **UART.** Lane 3 samples RX on UIO1 and emits TX on UIO5. A falling edge and a half-bit qualification launch the 8N1 echo. The first TX start follows RX by 34 clocks. Subsequent samples branch directly on each bit at 60 clocks per bit. [RX](../judge/receive.txt) and [TX](../judge/echo.txt) decoded the same eight bytes. This is a streaming echo with a generated stop bit, without framing-error recovery or independent queued TX traffic.
- **SPI.** Lane 1 observes SCLK on UIO2 and emits tokens. Lane 2 reads MOSI on UIO0, accumulates parity and drives UIO4. The master changes data at rising edges and samples at falling edges. It sends one command and one dummy byte. The first reply is zero. The second is FF for odd parity and 00 for even. For example [F4 00](../judge/command.txt) yields [00 FF](../judge/reply.txt). The decoder reads each direction separately. Chip select in the VCD is a fixture annotation. STOP/GO frames each transaction. Continuous chip-select handling is outside this test.
- **Concurrency.** Lane 0 releases UIO0 for input. Run UART alone, SPI alone and both together with the same 64 pairs. For each pair compare TX and MISO for all 720 clocks, including idle time. No differences occurred in 46,080 overlapping clock windows. Three lanes run rules and the fourth releases its pad.
- **I²C.** [Capture](../judge/stretch.vcd) · [decoder](../judge/address.txt). Two timed tables observe SDA via UIO1 and independently match the complete address byte. Lane 0 sinks SDA on UIO0 and lane 1 sinks SCL on UIO2. The bench resolves open-drain levels with the master each tick. The master waits for SCL release. Of 64 trials, 22 wrong addresses were NACKed, 21 low-range writes accepted and 21 high-range writes NACKed. All 42 address matches added 29 low clocks. The controller samples bit 7 to decide the write range. It assumes a known 1 MHz nominal schedule and one write attempt per GO. It does not implement arbitrary clock changes, repeated START or multi-master arbitration.

![Measured I²C sink and bus levels](../demo-video-kit/stretch.svg)

## Continuous target

[One uninterrupted SPI stream](../judge/continuous.vcd) carries 128 bytes after a single GO. An external clock and command drive the parity target. The clock spacing varies. Each high nibble determines the reply during the low nibble. There is no physical CS line or fixture CS in this capture. [Timing and recovery limits](VERIFICATION_V3.md#threshold-switch-evidence).

## Streaming and external framing

The original [burst compiler](../../compiler/protocols/bursts.py) provides Fixed Waveform Playback. Its UART TX, SPI and I²C programs are useful comparisons but cannot establish reaction to random inputs. The new tables bypass vector playback.

- [Low-speed USB](https://github.com/Elgoghel/tt-protocol-emulator/blob/704be7c4e6e6fdb9c7cd73d45d78031918fe0388/sim/test_protocol_gauntlet_35.py#L145-L149) uses a 40-clock bit period to serialize FIFO data with CRC and stuffing. The [signalling decoder](../phase6/sigrok/usb_ls_protocol.txt) uses a differential and framing adapter. No device enumeration, analog PHY or host interoperability was tested.
- [10BASE-T](../../sim/test_protocol_gauntlet.py#L74-L88) uses three clocks per Manchester half-bit. The host supplies preamble, delimiter, packet and FCS. The local oracle checks the frame and hardware receive bits. [Upstream timing](../phase6/sigrok/10base_t_timing.txt) checks intervals only. No magnetics, link negotiation or electrical compliance was tested.

## Public-randomness challenges

[Round 34,973,207](RECOVERY.md) followed the layout freeze but preceded the generator. [Round 34,998,183](CHALLENGE2.md) followed the committed generator by 71,002 seconds. Both used the frozen GDS digest and Quicknet randomness. Each tested five simulated machines with zero disagreements in 10,000 transactions. The second draw closes the code-ordering gap. Its round number was not preselected. These were reproducible author-run experiments.
