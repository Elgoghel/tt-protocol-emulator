# From wire observations to a synchronous model

See also [Preregistered Post-Code Challenge #2](CHALLENGE2.md) for a separate draw after the generator commit and another 10,000 held-out transactions.

The [emitter](../../decompiler/recover.py) reads a binary transition table, the observed symbol period and an array of passing intervals. It has no fixture callbacks. The [bench](../../decompiler/bench.py) owns the original target and runs an independent comparator. The HDL accepts one symbol per rising edge and registers the reply. Drive rst_n low for a rising edge at the beginning of each transaction.

| Device | States | Pairs | MQ / EQ | Left / right ps | Width ps | Mismatches / trials | Files |
|---|---:|---:|---:|---:|---:|---:|---|
| sensor | 7 | 21 | 170 / 3 | 739 / 2445 | 1706 | 0 / 2000 | [v](../phase6/recovered/recovered_sensor.v) · [sdc](../phase6/recovered/recovered_sensor.sdc) · [json](../phase6/recovered/recovered_sensor.json) |
| flash | 6 | 15 | 110 / 2 | 739 / 2445 | 1706 | 0 / 2000 | [v](../phase6/recovered/recovered_flash.v) · [sdc](../phase6/recovered/recovered_flash.sdc) · [json](../phase6/recovered/recovered_flash.json) |
| eeprom | 8 | 28 | 145 / 3 | 739 / 2445 | 1706 | 0 / 2000 | [v](../phase6/recovered/recovered_eeprom.v) · [sdc](../phase6/recovered/recovered_eeprom.sdc) · [json](../phase6/recovered/recovered_eeprom.json) |
| D | 10 | 45 | 132 / 4 | 4423 / 11537 | 7114 | 0 / 2000 | [v](../phase6/recovered/recovered_d.v) · [sdc](../phase6/recovered/recovered_d.sdc) · [json](../phase6/recovered/recovered_d.json) |
| E | 5 | 10 | 34 / 2 | 4339 / 11537 | 7198 | 0 / 2000 | [v](../phase6/recovered/recovered_e.v) · [sdc](../phase6/recovered/recovered_e.sdc) · [json](../phase6/recovered/recovered_e.json) |
| blind1 | 5 | 10 | 75 / 2 | 941 / 2057 | 1116 | 0 / 2000 | [v](../phase6/recovered/recovered_blind1.v) · [sdc](../phase6/recovered/recovered_blind1.sdc) · [json](../phase6/recovered/recovered_blind1.json) |
| blind2 | 6 | 15 | 69 / 3 | 941 / 2057 | 1116 | 0 / 2000 | [v](../phase6/recovered/recovered_blind2.v) · [sdc](../phase6/recovered/recovered_blind2.sdc) · [json](../phase6/recovered/recovered_blind2.json) |
| blind3 | 7 | 21 | 80 / 3 | 866 / 1940 | 1074 | 0 / 2000 | [v](../phase6/recovered/recovered_blind3.v) · [sdc](../phase6/recovered/recovered_blind3.sdc) · [json](../phase6/recovered/recovered_blind3.json) |
| blind4 | 8 | 28 | 117 / 3 | 941 / 1940 | 999 | 0 / 2000 | [v](../phase6/recovered/recovered_blind4.v) · [sdc](../phase6/recovered/recovered_blind4.sdc) · [json](../phase6/recovered/recovered_blind4.json) |
| blind5 | 9 | 36 | 117 / 3 | 941 / 2057 | 1116 | 0 / 2000 | [v](../phase6/recovered/recovered_blind5.v) · [sdc](../phase6/recovered/recovered_blind5.sdc) · [json](../phase6/recovered/recovered_blind5.json) |

Every JSON certificate contains a reset access word for each state and a distinguishing input suffix for each unordered state pair. Replaying the words checks reachability and distinguishability. This proves minimality of the recovered deterministic machine. The finite holdout comparison alone cannot prove equivalence to every possible implementation of an unknown device.

Each target has 2,000 unique 31-symbol holdout transactions. The driver excludes issued query words, checks the routed clone pin by pin, resets the behavioral device, and creates an independent expected reply trace. Icarus checks each registered bit. Yosys separately synthesizes each emitted module. The original 19-symbol test records are distinct from these holdouts.

## What the timing export means

The SDC creates a symbol clock with period equal to the acquired number of 60 MHz ticks. The earliest and latest input delays are the intersection of the passing sample intervals across all learned transitions and six extracted curves. The clock is referenced to the modeled launch. The specified difference is a conservative common eye width. The endpoints include loopback residuals. They describe an arrival contract for a symbol interface. They are not absolute device setup and hold measurements.

For sensor, flash and EEPROM, the inputs are the archived gate-level queries and measured tap limits. For D and E the archive provides learned tables and a legacy uniform software sweep. The new bench replays all 64 command values through the routed driver for each transition and checks readback. An external modeled timing fixture shifts the epochs by 0 through 15 ns in 2.5 ns increments to cover the larger windows. The legacy quantum is used only to convert physical time to the target's software units. These longer windows could not be spanned by the FF chain alone.

All ten devices are simulations. D uses three positive snippets and a CRC convention to find a prefix. Its recovered interface starts after unlock. E requires the previous transmitted bit as echo. The other devices use binary command tokens. No datasheet-free identification of physical peripherals has been established.

## Quicknet challenge provenance

[Raw JSON](../phase6/quicknet.json) · [numbered public round](https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971/public/34973207) · [seed and per-target results](../phase6/blind.json) · [generator](../../verification/blind_drand_gauntlet.py)

- Frozen Git timestamp was 2026-12-19 12:49:47 UTC. Quicknet round 34,973,207 was scheduled for 2026-12-19 23:29:45 UTC, 38,398 seconds later. The round formula is 1692803367 + 3 × (round − 1) in Unix seconds.
- The digest of the decoded signature equals the randomness field. The independent online drand-client check additionally verifies the BLS signature and compares the fetched round to the saved response with a pinned chain hash and key.
- The seed is SHA-256 over the 32 GDS digest bytes followed by the 32 randomness bytes. Its hex encoding is `cc178ba337eac68394b33227239aadbb0491fab254bb9996bcab67ab6f82ce26`. The per-fixture input is SHA-256 of the seed and a single byte 0–4. The input-zero cycle visits each state and has one rare reply. The other successors, replies, windows and beacon periods depend on the draw.

The public beacon establishes a later input to this reproducible experiment. The generator was written after drawing the round. There was no precommitted generation rule. The timestamp cannot establish that equivalent machines had never existed, exclude selection bias or certify an independently administered blind trial.

From the repository root with the frozen routed simulator prepared, run the following. The Node dependency is needed only for live signature verification.

```sh
npm install --no-save --package-lock=false --ignore-scripts drand-client@1.4.2
node scripts/verify_beacon.mjs
python -m decompiler.bench
python -m verification.blind_drand_gauntlet
python -m verification.check_phase6
```

## Constraint loading and input paths

[Ubuntu job](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50556203327/job/155996055902) · [Yosys and OpenSTA commands](../../scripts/recovered_sdc.sh)

OpenSTA 2.0.17 loaded the emitted SDC for each Yosys-mapped design and returned one min and one max path from the symbol pin. The TT Liberty SHA-256 is 34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad. The minimum and maximum slacks here refer to those symbol inputs on the small pre-layout recovered models. They say nothing about other unconstrained ports, the original routed chip's timing or a physical peripheral.

| Model and report | Min slack ns | Max slack ns |
|---|---:|---:|
| [recovered_blind1](../phase6/sta/recovered_blind1.rpt) | 1.01 | 214.29 |
| [recovered_blind2](../phase6/sta/recovered_blind2.rpt) | 1.03 | 230.86 |
| [recovered_blind3](../phase6/sta/recovered_blind3.rpt) | 1.00 | 164.26 |
| [recovered_blind4](../phase6/sta/recovered_blind4.rpt) | 1.17 | 280.88 |
| [recovered_blind5](../phase6/sta/recovered_blind5.rpt) | 1.04 | 214.15 |
| [recovered_d](../phase6/sta/recovered_d.rpt) | 4.58 | 171.15 |
| [recovered_e](../phase6/sta/recovered_e.rpt) | 4.44 | 138.05 |
| [recovered_eeprom](../phase6/sta/recovered_eeprom.rpt) | 0.88 | 147.17 |
| [recovered_flash](../phase6/sta/recovered_flash.rpt) | 0.87 | 213.81 |
| [recovered_sensor](../phase6/sta/recovered_sensor.rpt) | 0.86 | 180.56 |
