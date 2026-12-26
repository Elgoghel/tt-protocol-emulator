# V2 protocol and recovery tests

[README](../../README.md) · [Signoff](SIGNOFF.md) · [Proofs](PROOFS.md) · [Claim ledger](CLAIMS.md)

Simulation only. "RTL" is the source at `60198ea` compiled with Verilator. "Routed" is the gate netlist from [the hosted run](SIGNOFF.md), compiled with the same simulator with zero delays and a behavioral SRAM model. Delay is covered by static timing, not by these runs.

## Decoding by upstream sigrok

The hosted [verification run 51892096695](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/51892096695) samples the RTL pins and passes them to `sigrok-cli` 0.7.2. [The checker](../../verification/v2_decode.py) compares every decoded field with what was sent.

```text
Edge decode PASS master2500000 6
Edge decode PASS master2500001 4
Edge decode PASS master4000000 6
Edge decode PASS master4000001 4
Edge decode PASS master12500000 6
Edge decode PASS master12500001 4
sigrok fields PASS uart4800
Edge decode PASS uart4800 2
sigrok fields PASS uart9600
Edge decode PASS uart9600 2
sigrok fields PASS uart19200
Edge decode PASS uart19200 2
sigrok fields PASS uart38400
Edge decode PASS uart38400 2
sigrok fields PASS uart57600
Edge decode PASS uart57600 2
sigrok fields PASS uart115200
Edge decode PASS uart115200 2
sigrok fields PASS uart1000000
Edge decode PASS uart1000000 2
Full duplex PASS spi0
Full duplex PASS spi1
Full duplex PASS spi2
Full duplex PASS spi3
128 target addresses, ACK/NACK and repeated START PASS
```

Each `i2c` case writes to a wrong address, writes one to four bytes to the right one, gets a deliberate NACK on `0xFF`, then reads back after a repeated START.

## SPI and I2C targets on the routed netlist

`python -m sim.test_stride build/routed.v`. SPI runs at three system clocks per half period, which is 10 MHz at 60 MHz. Of the 64 SPI sessions, 60 deassert chip select after 0 to 14 clock edges and check that the next transfer is clean.

```text
SPI modes 0-3, 3 clocks per half, 64 sessions PASS
I2C write/restart/read PASS 128
exit 0
```

## UART and I2C controller on the routed netlist

UART checks ten full-duplex byte pairs at each rate, a start-bit glitch, a 2% baud error in each direction and a receive overflow. The controller checks clock stretching and NACK handling.

```text
compact UART 4800 glitch, +/-2%, overflow PASS
compact UART 9600 glitch, +/-2%, overflow PASS
compact UART 19200 glitch, +/-2%, overflow PASS
compact UART 38400 glitch, +/-2%, overflow PASS
compact UART 57600 glitch, +/-2%, overflow PASS
compact UART 115200 glitch, +/-2%, overflow PASS
compact UART 1000000 glitch, +/-2%, overflow PASS
controller 250000 write PASS 6 transfers
controller 250000 read PASS 4 transfers
controller 400000 write PASS 6 transfers
controller 400000 read PASS 4 transfers
controller 1250000 write PASS 6 transfers
controller 1250000 read PASS 4 transfers
exit 0
```

## Discovering, cloning and monitoring a switch

`python -m verification.v2_switch build/routed.v`. The device is a [simulated threshold switch](../../sim/threshold_switch.py). The learner sees only its pins.

```text
learned 14 343 4 325 [(1, '1011', 3344192), (8, '1000000110000111101011', 22224768), (13, '0010110100110001110100', 22230848)]
trace verified 512 trigger 643 witness 0x2836f80
2000 transactions PASS 643 02836f80
Synchronous symbol-level equivalence from reset: 16 pairs, 32 edges, 28 HDL rules, 0 mismatches
Recovered HDL PASS      468675 symbols
trace verified 512 trigger 643 witness 0x2836f80
trace verified 512 trigger 627 witness 0x2735f80
trace verified 512 trigger 595 witness 0x2533f80
PASS 10000 valid + 350 malformed, 28 rules, 3 first divergences, 0 reply mismatches
exit 0
```

The first line reads: 14 states learned, 343 membership queries, 4 learning rounds, 325 equivalence trials, then the three counterexamples with their hardware witness words. This run regenerated [`recovered_switch.v`](../judge/recovered_switch.v) byte for byte.

## State limits

`python3 -m docs.v2-evidence.state_limits` loads random minimal one-bit machines at each limit, and one state past it, through the chip's pins. [Source](state_limits.py). Output on the RTL, identical on `build/routed.v`:

```text
shadow 32: 0 false alarms, 64 of 64 faults caught with the right state in the witness
shadow 33: next_state out of range: 32
learned 32: guesses [2, 17, 30, 31, 32], final machine equals the device
alone 170: 510 words, 340 of 340 transitions reply correctly
alone 171: needs 513 words, does not fit
```

These are synthetic digital machines whose reference tables were known, so the learned result could be compared exactly.

## Full regression on RTL

`python -m pytest -q sim`. Some of these 99 tests replay archived V3 fixtures from Git history as regression inputs, so the total is not a count of V2 features.

```text
99 passed in 651.77s (0:10:51)
exit 0
```

## WebAssembly build

The hosted run compiles the same RTL to WebAssembly and compares it with native Verilator on every cycle.

```text
sha256sum build/web/rtl_sim.wasm
872c83dafd19dbc732297380fa3acf445b1a22ab6a654346c13031ae9659351b  build/web/rtl_sim.wasm
V2 trace SHA256 76a423d80821db717793342d2797f28022a4cd0ff8f867a23d815db627f365b5
{"cycles":42061,"outputs":387,"mismatches":0}
```
