# Blind protocol gauntlet on frozen V2

Drand picked 12 of 23 eligible protocols after the pool and rules were public. V2 was then programmed for each one through its SRAM tables. **12 pass, 0 partial, 0 fail**, read back by unmodified upstream `sigrok-cli` 0.7.2 (`libsigrokdecode` 0.5.3). No RTL, macro, layout or signoff file differs from `60198ea`.

This is simulation evidence. The pads come from the frozen RTL in Verilator, checked in part against the routed netlist. No chip, radio or real bus partner was involved.

## Results

Budget is 4 lanes of 512 words, 2048 in total. Frames are complete protocol frames, or subframes for S/PDIF.

| Protocol | Result | States used / budget | Lanes | Sim cycles | `sigrok-cli` output (excerpt) | Checked |
|---|---|---|---|---|---|---|
| **st7735** | PASS | 348 / 2048 (87 + 87 + 87 + 87) | 4 | 40,000 | `16-61 st7735-1: 10`<br>`67-112 st7735-1: 8D`<br>`118-163 st7735-1: 56` | 16 frames, 80 fields, 0 wrong |
| **swim** | PASS | 442 / 2048 (442) | 1 | 700,000 | `72661-72759 swim-1: write on-the-fly`<br>`73251-74270 swim-1: address 0xd9515c`<br>`74383-74647 swim-1: 0xcf` | 8 frames, 58 fields, 0 wrong |
| **dcf77** | PASS | 497 / 2048 (377 + 100 + 20) | 3 | 7.29 billion | `230001-291001 dcf77-1: Minutes: 4`<br>`310001-362001 dcf77-1: Hours: 22`<br>`600001-601001 dcf77-1: Date parity: OK` | 2 frames, 34 fields, 0 wrong |
| **cec** | PASS | 381 / 2048 (377 + 4) | 2 | 62.0 million | `4801-98401 cec-1: 8f:23:56:c2`<br>`96001-98401 cec-1: EOM=Y`<br>`26401-28801 cec-1: ACK` | 8 frames, 40 fields, 0 wrong |
| **ook** | PASS | 290 / 2048 (290) | 1 | 25.0 million | `1-601 ook-1: 1`<br>`4801-5401 ook-1: 0`<br>`24301-24301 ook-1: T` | 8 frames, 336 fields, 0 wrong |
| **ir_rc6** | PASS | 192 / 2048 (188 + 4) | 2 | 20.5 million | `22668-28001 ir_rc6-1: Toggle: 0`<br>`28001-49335 ir_rc6-1: Address: A7`<br>`49335-70668 ir_rc6-1: Data: F9` | 8 frames, 48 fields, 0 wrong |
| **sdcard_sd** | PASS | 985 / 2048 (243 + 243 + 256 + 243) | 4 | 200,000 | `93-273 sdcard_sd-1: Command: WRITE_BLOCK (24)`<br>`273-1233 sdcard_sd-1: Argument: 0xd75a920f`<br>`1233-1443 sdcard_sd-1: CRC: 0x58` | 8 frames, 96 fields, 0 wrong |
| **rc_encode** | PASS | 194 / 2048 (190 + 4) | 2 | 6.6 million | `301-2701 rc_encode-1: f`<br>`2701-5101 rc_encode-1: 0`<br>`29101-31801 rc_encode-1: Sync` | 8 frames, 104 fields, 0 wrong |
| **tlc5620** | PASS | 488 / 2048 (122 + 122 + 122 + 122) | 4 | 40,000 | `82-202 tlc5620-1: DAC select: DACD`<br>`262-742 tlc5620-1: DAC value: 106`<br>`82-742 tlc5620-1: Setting DACD register value to 1.37V` | 8 frames, 136 fields, 0 wrong |
| **iec** | PASS | 1026 / 2048 (342 + 342 + 342) | 3 | 4.5 million | `191-1031 iec-1: 3D`<br>`191-1031 iec-1: LM`<br>`5342-6442 iec-1: EOI` | 8 frames, 168 fields, 0 wrong |
| **spdif** | PASS | 616 / 2048 (360 + 59 + 4 + 193) | 4 | 245,450 | `428-506 spdif-1: Preamble B`<br>`506-975 spdif-1: Audio 0x870504`<br>`1033-1053 spdif-1: P: 0` | 392 subframes, 2352 fields, 0 wrong |
| **em4305** | PASS | 1336 / 2048 (115 + 362 + 347 + 512) | 4 | 13.0 million | `6137-7041 em4305-1: Write word`<br>`7297-8389 em4305-1: Addr: 11`<br>`9293-11681 em4305-1: Data: 1A`<br>`19869-22257 em4305-1: Column parity OK` | 8 frames, 592 fields, 0 wrong |

`results.json` holds the same data for machines, with the exact `sigrok-cli` command, the SHA-256 of each raw capture and more decoder output. `captures/` holds the captures.

**Routed netlist.** The post-route netlist from the GDS run of `60198ea` gave the same pad changes, on the same clocks, as the RTL for all 12. That covers the whole run for st7735, swim, sdcard_sd, tlc5620, spdif. For the other 7 it covers the first 700,000 clocks, because the netlist simulates about 200 times slower. For dcf77 that is only the first 12 ms.

**Negative control.** Flipping one payload bit on its way into the chip made the comparison fail, as it should, for st7735, swim, sdcard_sd, rc_encode, tlc5620, iec, spdif, em4305. The 4 longest runs have no such control.

## Limits per protocol

- **st7735.** One command and four data bytes per select. Command bytes are payload mapped onto the 36 codes the decoder knows, it raises KeyError on others. Lanes: 0 MOSI, 1 CLK, 2 CS#, 3 D/C#.
- **swim.** Entry sequence, then write-on-the-fly frames of four bytes, parity made and every ACK checked by the table. The byte count is fixed in the table. Bench models the STM8. No read command. Lanes: 0 SWIM.
- **dcf77.** Baseband pulse per second as a receiver outputs it, not the 77.5 kHz carrier. Host supplies date and time as BCD fields. Marker bits, three parities and the missing 59th pulse come from the tables. Lanes: 0 DATA, 1 0/100/200 ms marks, 3 10 ms tick.
- **cec.** Four-block frames. The table releases the line for ACK but does not act on the answer. No arbitration. Bench models the follower. Lanes: 0 CEC, 3 0.3 ms tick.
- **ook.** Eight preamble ones and a trailing stop one are table-made. Without the stop bit the decoder appends a false 1 to frames ending in 0. Lanes: 0 data.
- **ir_rc6.** Mode 0, envelope only, no 36 kHz carrier. Forty idle units between frames. With seven the decoder took part of the gap for a leader and lost a frame. Lanes: 0 envelope, 3 444 us tick.
- **sdcard_sd.** CMD and CLK lines only. V2 sends both the host command and the R1 reply. CRC7 is computed on chip by one lane. No DAT transfer and no other reply type. Commands limited to the 18 the decoder pairs with R1. Lanes: 0 CMD, 1 CLK, 2 CRC7 state machine, 3 CRC strobe.
- **rc_encode.** PT2262 style remote frames, baseband envelope. Host sends each pin as 0, 1 or 2 and the table picks the pulse pair. Lanes: 0 code word, 3 100 us tick.
- **tlc5620.** Eleven-bit writes to four channels, LOAD and LDAC. Lanes: 0 DATA, 1 CLK, 2 LOAD, 3 LDAC.
- **iec.** Commodore serial bus talker with byte handshake and EOI. Bench models the listener. No turnaround to talk. Lanes: 0 DATA, 1 CLK, 2 ATN.
- **spdif.** 48 kHz stereo at exactly 625 clocks per subframe. One 192-frame block and the start of the next. Preambles, biphase, block count and parity made on chip. Lanes: 0 S/PDIF, 1 raw bits and block flag, 2 frame strobe, 3 192-frame counter.
- **em4305.** Coil drive for write word: 125 kHz carrier and gaps. Row, address and column parity made on chip. No login, no tag reply, no RF. The decoder counts in double field clocks because its fixed 300 clock limit cuts nine ones in a row, and at default options it reads 6 of 8 frames. Lanes: 0 coil drive, 1 frame bits, 2 parity strobe, 3 8-column parity register.

Three buses need a partner to answer. `peers.h` models a CEC follower, an STM8 SWIM target and a Commodore listener. They share the open-drain wire with V2 and can only pull it low. What they send must decode correctly, but it is left out of the field counts. The locked rules say a partner sits "on its own lines". On these buses it cannot, because the answer comes back on the same wire.

## Check the draw yourself

The claim is that the pool and the rules were public before the random number existed. Commit dates can be forged, so do not use them.

1. **Lock.** Commit `4e570d1ad88406ab5ec1b395fc68bc44d83ff81e` holds the pool, the rules and `draw_plan.json`, which names Quicknet round 35159832 and the SHA-256 of every lock file. It holds no beacon.
2. **When GitHub received it.** These timestamps are set by GitHub, not by the author. The first is the push. The second is the workflow runs that the push started.
   ```sh
   gh api 'repos/Elgoghel/tt-protocol-emulator/activity?ref=refs/heads/claude/project-thread-ss8roe'
   curl -s 'https://api.github.com/repos/Elgoghel/tt-protocol-emulator/actions/runs?head_sha=4e570d1ad88406ab5ec1b395fc68bc44d83ff81e' | grep created_at
   ```
   Expect the push at 2026-12-26T10:51:44Z and the runs at 10:51:47Z. `push_evidence.json` is a copy, in case GitHub drops them later. The copy alone proves nothing. Drop `?ref=...` from the first call to list pushes to every branch and see that no other lock was tried.
3. **When the round was published.** Quicknet publishes round `n` at `1692803367 + 3 * (n - 1)` Unix time. Round 35159832 is 2026-12-26T11:01:00Z, 9 minutes and 16 seconds after the push.
   ```sh
   date -u -d @$((1692803367 + 3 * (35159832 - 1)))
   ```
4. **The random value.** Fetch it from drand, or from Cloudflare's independent node. Both must match `drand_beacon.json`.
   ```sh
   C=52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971
   curl -s https://api.drand.sh/$C/public/35159832
   curl -s https://drand.cloudflare.com/$C/public/35159832
   ```
   Expect randomness `a017deda6ef0b2e06594367b69d7418c9135e79bb6e95fcd257edf79752cd42c`. `python3 experiments/blind_gauntlet/drand.py --check` verifies the BLS signature offline, so neither server has to be trusted.
5. **The draw.** `python3 experiments/blind_gauntlet/select_blind.py --check` sorts the pool by `SHA-256(randomness:decoder)` and takes the first 12. `build_pool.py --check` rebuilds the pool from the installed decoders.
6. **Order of work.** Draw commit `bf34c32` holds the beacon and the draw and no protocol program. The first program appears in the next commit.

## Reproduce

Ubuntu 24.04, full git history, no network needed after installation.

```sh
sudo apt-get install -y sigrok-cli verilator g++
pip install py_ecc
python3 experiments/blind_gauntlet/repro.py
```

The recorded run was made from a fresh clone, took 106 minutes on 4 cores and exited 0. Most of that is DCF77, which needs two real minutes at 60 MHz. The script checks the lock, the draw and the frozen files, simulates, decodes, compares every pad capture and `results.json` with the committed ones, and exits nonzero on any difference.

`python3 experiments/blind_gauntlet/repro.py --quick` does everything except simulate DCF77 again. It decodes DCF77 from its committed capture and takes about 9 minutes on 4 cores. One protocol: `repro.py em4305`.

## What was tuned after the draw

The programs were written after the draw and debugged until they decoded. That is normal engineering, but it means a match shows that V2 can be programmed for the protocol, not that a first attempt works. These choices were made to suit the decoder.

- **ook.** The first version left the line low after a final 0, and the decoder's timeout added a 1. The table now sends a stop bit, and the expected output includes it.
- **ir_rc6.** With a 7-unit gap the decoder misread part of the gap and lost a frame. The gap is now 40 units. The decoder also prints some headers twice with the same samples and text. Such exact duplicates count once.
- **em4305.** The decoder ends a write after 300 field clocks of carrier, which cuts nine ones in a row. The wire keeps 125 kHz timing. The decoder options count in double field clocks with every other limit halved.
- **spdif.** The decoder calibrates on its first three pulse widths, so V2 sends 420 clocks of calibration pulses from GO.
- **swim.** This decoder needs the sample rate at start, which `sigrok-cli` provides only from a session file. The capture is first converted with `sigrok-cli -O srzip`, unchanged.

## Pool choices to question

- 111 decoders are installed and 23 were eligible. `pool_manifest.json` gives a reason for each of the other 88. The largest groups are 51 decoders that read another decoder's output and 19 protocols this project had already generated.
- `flexray` and `usb_power_delivery` were left out because their CRCs are wider than V2's 16-bit CRC hardware. Both would probably have been PARTIAL or FAIL, so read the score as covering the eligible pool, not every protocol sigrok knows.
- Payload is SHA-256 output. Where a field has illegal values, the byte is mapped into the legal range: ST7735 command codes, SD command numbers, dates and times, Commodore addresses, and PT2262 pins.
- Only the annotation classes named in each `sigrok-cli` command are compared. They include each decoder's warning and error classes where it has them.
