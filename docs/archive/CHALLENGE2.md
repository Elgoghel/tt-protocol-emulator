# Preregistered Post-Code Challenge #2

Five new simulated machines passed 10,000 held-out transactions (310,000 symbols) with zero mismatches. The [first challenge](RECOVERY.md) used round 34,973,207. Its outputs remain separate.

- [Generator revision](https://github.com/Elgoghel/tt-protocol-emulator/blob/de04c00c16ca355cd5fb7ffc07bb58b5d222f0b0/verification/blind_drand_gauntlet.py) `de04c00c16ca355cd5fb7ffc07bb58b5d222f0b0` was committed on 2026-12-20 at 00:35:11 UTC.
- Generator SHA-256 `f08b7a497cbf65ce30d17f9e4c89c02f8a4270e9dfcc48f11391fc876e79c95c`. The LF checkout and the commit blob were byte-identical.
- [Quicknet 34,998,183](https://api.drand.sh/52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971/public/34998183) at 2026-12-20 20:18:33 UTC followed the code by **71,002 seconds**. The unchanged [result JSON](../challenge2/blind.json) counts 113,326 seconds from the earlier silicon freeze.
- One latest-round draw. The [raw response](../challenge2/quicknet.json) passed both the signature digest and drand-client 1.4.2 BLS checks. SHA-256 of the concatenated decoded GDS digest and randomness bytes gave `b5d23131747dcfbf69ccaaa9a05e36e1c666f9f00a92500335ca3fc1301dadb2`.
- The code predates the randomness. The round number was not preselected. This is reproducible evidence about the committed generator and these fixtures, without an independent challenge administrator.

## Reproduction

Use a separate clean LF clone of the generator revision with the frozen submission and TT Liberty cached in build. Copy only this directory's quicknet.json over docs/phase6/quicknet.json in that disposable checkout. The generator writes into the original output locations. Preserve the first experiment in the submission checkout.

```sh
python verification/freeze_guard.py --artifacts
npm install --no-save --package-lock=false --ignore-scripts drand-client@1.4.2
node scripts/verify_beacon.mjs
python -c "import verify_submission as v; v.prepare(v.B/'tt_submission.zip')"
python -m sim.fastpins build/routed.v
python -m verification.blind_drand_gauntlet
```

All commands exited 0. [Execution log](../challenge2/replay.log) · [Verilog, SDC and certificates](../challenge2/recovered). In the submission checkout, run `python -m verification.check_seal` and `bash scripts/recovered_sdc.sh` with Ubuntu Yosys and OpenSTA. Challenge #2 timing reports have the prefix `second_`. Their min and max paths cover the symbol input on the mapped recovered machines at TT. The timing windows use the same six extracted curves and modeled target responses as the first study.

## [Ubuntu OpenSTA results](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50675314022/job/156368395929)

| TT report | States | MQ / EQ | Min slack ns | Max slack ns | Mismatches |
|---|---:|---:|---:|---:|---:|
| [blind1](../challenge2/sta/second_recovered_blind1.rpt) | 5 | 52 / 2 | 1.01 | 130.92 | 0 / 2,000 |
| [blind2](../challenge2/sta/second_recovered_blind2.rpt) | 6 | 39 / 2 | 0.99 | 264.12 | 0 / 2,000 |
| [blind3](../challenge2/sta/second_recovered_blind3.rpt) | 7 | 63 / 2 | 1.11 | 280.91 | 0 / 2,000 |
| [blind4](../challenge2/sta/second_recovered_blind4.rpt) | 8 | 136 / 3 | 1.02 | 180.92 | 0 / 2,000 |
| [blind5](../challenge2/sta/second_recovered_blind5.rpt) | 9 | 118 / 2 | 1.01 | 147.43 | 0 / 2,000 |
