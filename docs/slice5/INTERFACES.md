# Slice 5 interface contract (historical Gate 1C proposal)

These two SystemVerilog declarations are design drafts. They are outside the project source list and have no behavioral implementation. The existing 60 MHz chip and host command set are unchanged. The approved design uses one 32×8 timing line. Four-phase reuse remains an experiment.

## Shared conventions

- Rising-edge clock. Synchronous active-low reset takes priority over clear. Clear takes priority over transfers. Reset forces all valid, drive and lock outputs low. Streams transfer when valid and ready are high on the same edge. A producer holds the full payload stable under backpressure.
- One tick in a Q8 timestamp is 1/256 of a reference clock, nominally 65.1043 ps. Bits 47:8 are the 40-bit clock epoch. Bits 7:0 encode the fraction. Use modular subtraction. Intervals must be less than half the counter range. Use nearest rounding with ties toward positive infinity.
- The timing block delivers a registered timestamp stream. Connect rx_valid, rx_ready, rx_ts_q8, rx_level, rx_bad and rx_overrun to the corresponding estimator edges. During acquisition, route the stream exclusively to the estimator. Reject invalid captures or overruns. A synchronous two-flop sampler alone cannot preserve sub-cycle phase.
- Run acquisition with the sequencer halted and output enables released. The host reads the result and compiles timing into an SRAM program before GO. No additional external pins are reserved by this draft.

## 5a · Edge interval period estimator

Source declaration in `tt_period_estimator.sv`. The estimator accepts one selected wire. The input must contain binary transitions with a common underlying unit interval. The estimator measures symbol timing under that contract. It does not infer framing, polarity, data encoding or protocol semantics from baud rate.

**Acquisition.** Pulse arm for one cycle when busy, locked and result_valid are low. Snapshot all configuration, clear statistics and start the timeout. The first edge supplies the starting timestamp. Collect cfg_min_intervals subsequent good intervals, between 4 and 64 inclusive. Consecutive levels must alternate. Reject zero gaps, stale timestamps, bad captures or overrun. A small FIFO or timestamp RAM must allow acquisition to continue during candidate evaluation. When it fills, propagate backpressure and treat an upstream overrun as a failed acquisition.

**Candidate rule.** Let d be the shortest valid interval in Q8 ticks. Enumerate round(d/m) for m from 1 through cfg_max_multiple, retaining distinct values inside the configured period bounds. With a guaranteed one-edge-per-symbol training pattern restrict m and all fitted multiples to one. For each candidate p, fit each interval dᵢ to kᵢ = round(dᵢ/p). Reject k outside 1 through cfg_max_multiple. Refine p to round(sum(dᵢ)/sum(kᵢ)), check bounds again, then require every absolute residual |dᵢ − kᵢp| ≤ cfg_tolerance_q8. Use at least 48 bits for interval arithmetic and 54 bits for the sum. Deduplicate refined periods. Multiple distinct survivors mean ambiguity. Never select a harmonic just because it has the lowest residual.

**Result.** Busy remains asserted during capture and evaluation. Return the status, the accepted interval count and, only on success, period, maximum residual, idle metadata and the last edge as phase anchor. A valid result is held until acknowledged. The timeout counts reference cycles from arm, including processing time. A timeout or bad sample takes precedence over a simultaneous successful fit. Lock asserts on success. After acquisition, an upstream error or three consecutive out-of-tolerance intervals drops locked and sets sticky lock_lost. Clear resets acquisition, pending reply and lock_lost. With unknown idle, idle_known stays low.

| Status | Meaning |
|---|---|
| 0 | Unique period inside the configured range |
| 1 | Ambiguous multiples |
| 2 | No consistent candidate |
| 3 | Timeout, including lack of edges |
| 4 | Stream overrun, bad timestamp, invalid level sequence or wrap ambiguity |
| 5 | Invalid configuration, including zero minimum, inverted bounds or zero timeout |
| 6–7 | Reserved |

**Test vectors.** With limits 6–12 clocks, tolerance one Q8 tick and maximum multiple 4, gaps of 8, 16, 24 and 8 clocks identify an 8-clock period (2048 in Q8, nominally 7.5 Mbaud). With limits 4–12 clocks, the same trace permits both 4 and 8 clocks. Return ambiguous. An alternating training pattern with four 8-clock gaps resolves this to 8. An idle line times out.

**Integration gate.** The existing L* fixture uses an eight-clock schedule with a fixed phase origin. Do not release membership queries on an incompatible lock. A later scheduler must map the returned period and anchor onto the real issue, sample and response edges. Respect the three-cycle minimum between dependent SRAM actions, including on fractional periods. An eight-clock lock still requires a known response offset and reset sequence. Verify the schedule independently with a preamble before starting queries.

## 5b · Sub-cycle capture, launch and round-trip deskew

Source declaration in `tt_subcycle.sv`. Capture and launch share the epoch. For PHASES=1 use code {coarse[4:0],fine[2:0]}. Tie the other clocks low and phases_valid high. For PHASES=4 use {sector[1:0],coarse[2:0],fine[2:0]}. The reference is sector zero. A separately validated generator must supply the three other phases and phases_valid. Do not derive quadrature from an RTL counter at 60 MHz. The 24-stage estimate counts one reused delay line. It excludes reference matching, phase generation, selection, phase error correction and extra differential paths.

**Configuration and safety.** Program trims while disabled. Bits 10, 9, 8 and 7:0 of trim_addr select channel, polarity, bank and entry. Bank zero holds signed 16-bit Q8 timing corrections for raw codes 0–255. Bank one holds implementation-specific physical trim controls, with indices 0–31 for coarse stages and 32–39 for fine pairs. Reject invalid addresses and unsupported trim words. A synchronous trim_commit atomically activates a complete set after validation. trim_valid indicates usable calibration. Digital gain correction cannot recreate missing bins. Clear aborts work, releases the pad and drops pending results and sticky faults while preserving committed trims. Reset also invalidates trims. Loss of required phases, invalid mode or a fatal calibration error sets sticky fault and inhibits driving. Enable requires a stable epoch, trim_valid and phases_valid.

**Capture.** Mode 0 timestamps sense_async[sense_select]. Encode true edge phase after metastability containment and bubble handling. Preserve the sampled level and uncorrected code. Apply correction with carry or borrow into epoch. Mark undecodable samples bad. In mode 1 capture both inputs independently and match same-polarity edges within cfg_pair_window clocks. Timestamp channel 0 and return signed modulo-unwrapped signal minus reference in rx_delta_q8. A missing partner marks the event bad. Outside mode 1 the delta is zero. A full output queue must leave the pending sample unchanged and set sticky rx_overrun on lost data.

**Launch.** Accept at most one outstanding request. Capture the deadline, level, enable and tag on tx_valid and tx_ready. Require at least cfg_min_lead full clocks and less than half the timestamp range. Select the calibrated local launch tap and switch only at that deadline. Preserve the previous pad state until launch. A late or ambiguous request never drives an unintended transition. Hold completion until acknowledged, with the original tag. Status 0 means issued, 1 late, 2 invalid deadline, 3 invalid trim or missing phase, 4 illegal mode and 5 internal fault. Codes 6 and 7 are reserved. Completion indicates internal launch, with no promise about pad propagation. External drive arbitration must preserve shadow-mode high impedance.

**Deskew.** Mode 2 reserves the launcher and return channel. With the external loop wired and verified, pulse cal_start when idle. Generate a pulse with the requested polarity, match one returned edge on input 1, then rearm. Time out each observation independently. For each polarity accumulate measured round trip minus cal_expected_q8. After cal_count valid returns, store round(256 × sum / cal_samples) as signed Q16. Discard incomplete measurements and keep the last successful correction on failure. Use a signed 64-bit accumulator, widen before scaling and flag overflow before narrowing to 40 bits. A count of 100 reproduces the averaging convention. cal_done is a one-cycle pulse. Hold cal_status, cal_samples and the last successful offset until the next run or reset. cal_apply subtracts the selected polarity correction from received timestamps, with proper signed rounding. Do not split a round-trip measurement into one-way offsets without independent information.

| Calibration status | Meaning |
|---|---|
| 0 | Completed all samples |
| 1 | Zero count or timeout, wrong mode or invalid trim |
| 2 | Missing return within the timeout |
| 3 | Bad capture, ambiguous partner or overrun |
| 4 | Arithmetic overflow |
| 5 | Phase lock lost |
| 6–7 | Reserved |

**Before RTL integration.** Demonstrate separate rising and falling trim range, edge ordering at every sector boundary, recovery time, synchronizer behavior, clock constraints, held responses under backpressure and safe disabled outputs. Keep delay cells and matched routes under physical constraints. The synthesizable controller needs an explicitly placed timing island and extracted delay validation. These interface declarations do not create or validate that island.
