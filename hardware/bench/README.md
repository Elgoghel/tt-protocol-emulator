# V2 hardware bench

Frozen V2 (`60198ea`) on a Tang Nano 20K, a Pico playing an unknown chip, and a Pico driving the bus.
The host learns the unknown chip through V2's own shadow comparator, loads the result into V2's SRAM,
swaps V2 in for the chip, then has V2 catch a wrong reply, one clock wide, injected inside its compare window.

**Status: everything here passes in simulation. No board has been touched yet.**

## Bring-up

Wire it from [WIRING_MAP.md](WIRING_MAP.md), GND first. Then, from this folder:

```sh
bash setup.sh                                   # once, then run the two lines it prints
(cd prebuilt && sha256sum -c SHA256SUMS)

# hold BOOTSEL while plugging in each Pico, then copy its file to the drive that appears
#   Pico #1: prebuilt/pico_target.uf2     Pico #2: prebuilt/pico_host.uf2
openFPGALoader -b tangnano20k prebuilt/tangnano20k-div1.fs

python3 host/run_bench.py buses                 # known protocols first: proves the wiring
python3 host/run_bench.py                       # everything
python3 capture/capture.py spi flash i2c eeprom uart mystery clone fault --report runs/<run>/report.json
```

`setup.sh` is for Ubuntu 24.04. On Windows, use WSL2 and attach each USB device with `usbipd`. That route is untested.
If the ports are not found by themselves, name them with `--fpga`, `--target` and `--host`.

Run `buses` first. If it fails on one part, that part's wires are wrong, and nothing else matters yet.
It erases the last sector of the flash and rewrites the last page of the EEPROM.

LEDs, left to right by pin 15 to 20: heartbeat, V2 running, fault, USB traffic, V2 driving MISO, reset.
Button S1 resets V2.

Each run writes a time-stamped folder in `runs/` with `report.json`, the 512-clock recording as
`flight.vcd`, the recovered Verilog, and `SHA256SUMS`.

## No boards? Same scripts, simulated wires

```sh
python3 host/run_bench.py --sim --words 100     # about 4 minutes
bash sim/dryrun.sh                              # all checks, exits 0 or stops at the first failure
GATES=1 bash sim/dryrun.sh                      # also the synthesized gates, not only the source
```

The simulator runs the real UF2 files on RP2040 models and the real FPGA top in lockstep with the ASIC RTL
and IHP's SRAM model. The three clocks are independent, and two drivers fighting over a wire is an error.

## Rebuilding

```sh
# The first Pico build also downloads picotool.
make -C fpga                 # yosys, nextpnr-himbaechel, gowin_pack. About 8 minutes
make -C fpga CLK_DIV=2       # 13.5 MHz
make -C fpga flash           # openFPGALoader
make -C fpga vendor          # Gowin EDA. Written but never run: no gw_sh was available
cmake -S pico -B sim/build/pico -G Ninja && ninja -C sim/build/pico
python3 tools/wiring.py      # after editing wiring.json
```

## What to know before trusting a result

- **V2 runs at 27 MHz, not at its ASIC clock.** That is the board's crystal, used directly. The open flow
  does not close much above 50 MHz on this part.
- **The wrapper adds two flip-flops on UIO5.** V2's shadow comparator reads that pad with no synchronizer
  of its own, while its clock, sample and select inputs have one. With a device on its own clock that is a
  metastability risk. The FPGA wrapper fixes it outside V2. The real chip will need the same two flops on
  the board, or a device that shares its clock.
- **Those two flip-flops delay the reply by about two V2 clocks, and the bench has room for that.** The device
  answers after SCLK rises and V2 compares only after SCLK falls, about 47 clocks later at the default rate. In
  the simulated capture the latest reply came about 10 clocks after the rise, so it is still for about 37 clocks
  before comparing starts. SCLK passes two flip-flops inside V2 as well, so the two delays line up. The window
  length also leaves room for them. A program that compares sooner after the reply edge must add the two clocks.
- **V2 does not catch every one-clock glitch.** This bench's shadow program compares on every V2 clock, but
  only inside one window per symbol: about 22 of the 108 clocks, starting just after SCLK falls. A one-clock
  flip anywhere else is missed. Swept in simulation at 27 MHz in steps of 3 clocks: caught with the injector
  waiting 0 to 21 clocks after SCLK falls, missed at 24 to 63. Comparing during SCLK high would raise false
  alarms, because the reply edge comes from another clock and lands anywhere in there. The injector is aimed
  inside the window on purpose.
- **The analyzer can miss a real glitch.** One V2 clock is 37 ns and samples are 41.7 ns apart, so about one
  fault in nine falls between samples. When the fault is inside the compare window, TRIG and the flight
  recorder still show it. For a picture that always
  shows the glitch, load the 13.5 MHz bitstream.
- **Learning is not a proof.** The model is confirmed by random words plus a W-method suite. A device with
  a hidden state behind a longer secret than those words reach would get through.
- V2 speaks to the mystery bus and works as an SPI target here. I2C and UART traffic runs between the Picos
  and the memory chips. V2 does not play those two roles on this wiring.
- Only the Tang Nano 20K has pins and a build. `make BOARD=...` refuses any other board.

## Layout

| Path | What |
|---|---|
| `fpga/` | V2 wrapper, block RAM shim, UART bridge, constraints, build |
| `pico/` | both firmwares |
| `host/` | `run_bench.py`, table compiler, serial links |
| `capture/` | sigrok recording and decoding |
| `sim/` | formal proof, lockstep, whole-bench simulator, `dryrun.sh` |
| `prebuilt/` | bitstreams, UF2 files, checksums |
| `wiring.json` | the one source for the wiring map, the checks and the simulator |
