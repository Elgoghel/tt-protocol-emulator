# Program an unfamiliar wire protocol

[Overview](README.md) · [Architecture](ARCHITECTURE.md) · [Runnable source](sim/pulse_pair.py)

Suppose a sensor requests service by sending a **short high pulse followed by a long high pulse**. A short pulse lasts 8 clocks and a long one lasts 32. Leave 16 low clocks between them. The sensor needs a latched high acknowledgement after the second falling edge. A lone long pulse or two short pulses must leave the output low.

## 1. Pick the pins and timebase

Use UIO1 as input and lane 0 on UIO0 as the output. At 60 MHz, a tick is about 16.67 ns. A timer threshold of 20 ticks separates 8 from 32 with room for the synchronizer. Begin each test stopped, low and at state 0. Each test starts with GO. Only the input changes while running.

## 2. Turn the rule into a table

Addresses are 16 × state + 8 × level + event. Event 2 is rising, 3 falling and 5 a timer deadline with the bit counter at zero. Mask 2 listens for edges. Mask 3 listens for edges and deadlines. An early falling edge takes the short branch. If the signal remains high, the timer expires first.

| Key | State | Event | Next | Action |
|---:|---:|---|---:|---|
| 10 | 0 | Rise | 1 | Clear output and start 20-clock timer |
| 19 | 1 | Fall | 3 | Remember short |
| 29 | 1 | Deadline high | 2 | Remember long |
| 35 | 2 | Fall | 0 | Reject lone long |
| 58 | 3 | Rise | 4 | Start second timer |
| 67 | 4 | Fall | 0 | Reject two shorts |
| 77 | 4 | Deadline high | 5 | Arm acknowledgement |
| 83 | 5 | Fall | 0 | Drive high |

The last entry uses state 5, level 0, event 3. Its action sets output 1 with pin command 2. The new state is 0 and the next mask is 2. The command persists until another rule changes it.

## 3. Compile and load

From the repository root, print the actual SRAM image.

```sh
python -c "from sim.pulse_pair import program; print({k:hex(v) for k,v in program().items()})"
```

The [program](sim/pulse_pair.py) uses these operations. Only eight keys are reachable under the stated pulse contract.

```python
from compiler.runtime import configure, packet, write_word
from sim.pulse_pair import program

setup = packet(0) + configure(1, mask=2, idle=0, source=1)
for address, action in program().items():
    setup += write_word(1, address, action)
```

The first argument to configure and write_word is a bit mask. Value 1 selects lane 0. Send the setup once. Drive the input low for eight clocks, issue GO, then supply the pulse train.

## 4. Exercise both branches

With Python, NumPy and Node on PATH, run the bundled Verilator-WASM model.

```sh
python -m sim.pulse_pair
```

Expected output

```text
[8, 32] => 1
[8, 8] => 0
[32] => 0
8 SRAM entries PASS. Open build/judge/pulse_pair.vcd
```

Open the file with `gtkwave build/judge/pulse_pair.vcd` and add **pulse** and **accept**. The three RUN windows are concatenated with the host setup removed. The first pair falls at clock 64 and the acknowledgement rises at clock 68. Two clocks synchronize the pin and two retire the SRAM action. The second pair uses the same first pulse but a shorter second pulse. Its output stays low.

## 5. Change the contract

Try 12 and 28 in place of 8 and 32 in the test vectors. The same table should work. Then try two long pulses from separate resets. To handle jitter near the threshold, specify what happens on coincident timer and edge events before expanding the tests. Edges take priority. This tutorial omits a maximum gap timeout, so the first short pulse remains remembered indefinitely while RUN stays asserted.
