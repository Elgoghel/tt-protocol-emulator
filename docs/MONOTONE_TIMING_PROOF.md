# Sub-cycle decision record

Slice 7 selects the additive calibrated chain (B) for extraction, with 67.42 ps rising and 67.98 ps falling SS 100-shot RMS in simulation. No reversal appeared in 60,000 sampled cases across corners and polarities. The dynamic clamp and moving-median brownout detector are archived as rejected experiments. Preserve their reproducible comparisons below. Keep the chain outside the production netlist pending digital signoff and a complete Tiny Tapeout precheck. Neither island is part of the digital GDS. Neither has demonstrated picosecond precision on silicon. Dynamic tap calibration is a one-period measurement, requiring a settled line, an externally selected edge polarity, a stable select throughout launch and fresh calibration after PVT changes. This is not a continuously tracking DLL.

## Ordering proof

In A the replica compares successive delayed signal edges against a reference delayed by one sector and the same number of fast buffers. Count consecutive passes up to eight. Set K = max(1,count − 1). For fraction u in [0,255], floor(uK/256) is nondecreasing and at most K − 1. Define D(j) as the sum of the first j slow-minus-fast delays. Within a sector ordering holds if each difference is positive. At boundary i the exact margin is C(i) − D(K−1). Thus a sufficient worst-case condition is min C > (K−1) max difference, with positive differences. Nominally the pass count itself guarantees this. Independent replica mismatch needs guardband. The extra reserved step improves margin but cannot prove an unconditional guarantee for unbounded Gaussian mismatch. The design saturates at seven positions, even on a fast die. It cannot fill a fast sector.

In B, fixed-residue selection floor((scale × command + residue)/4096) never decreases with command. Each extra physical buffer adds positive delay. This proves nondecreasing order across every boundary for the ideal shared path. Repeated codes can tie. A changing residue deliberately dithers individual shots and can reverse neighboring requests on different cycles. Summing N selections telescopes to within one tap of the desired total. The guarantee on *time* also needs matched output mux paths with differential error smaller than the minimum added delay. Routing and output slew can break this condition. Neither proof covers asynchronous sampling hazards.

## Reproduction

Run `python -m model.monotone_timing_opt` and `python -m sim.test_monotone_timing LIB_DIRECTORY`. Each row has 10,000 independent dies, 31 boundaries per die and 100 repeats at a uniform 12-bit command per die. The Monte Carlo uses pinned SG13CMOS5L Liberty arcs, independent 2% per-cell variation, 5 mV RMS common shot ripple, 0.15 ps stage noise and 20 ps external jitter. Reported TX error includes systematic full-scale error against 16,666.7 ps. Averaging cannot remove that bias. A uses the nominal corner span selection, B counts complete buffers after one reference clock. No fitted INL correction.

| Corner | Edge | Fixed reversals /31 | A K | B scale | A/B minimum margin ps | A RMS single/100 ps | B RMS single/100 ps |
|---|---|---:|---:|---:|---|---|---|
| FF | rise |0|7|161|258.71 / 93.86|614.32 / 609.24|92.53 / 35.49|
| FF | fall |0|7|167|150.08 / 90.31|597.00 / 591.79|90.29 / 31.49|
| TT | rise |0|6|111|55.07 / 133.26|214.72 / 201.79|112.75 / 58.72|
| TT | fall |31|4|117|113.96 / 128.54|258.45 / 247.95|102.53 / 39.91|
| SS | rise |31|4|76|152.84 / 195.42|348.07 / 339.50|134.05 / 67.42|
| SS | fall |31|3|80|219.69 / 188.72|461.16 / 454.51|132.10 / 67.98|

Both alternatives had zero observed reversals. B margin is the minimum physical buffer increment before quantization. Icarus checks the actual A differential endpoints and all 8,192 map inputs per corner and polarity, plus B calibration, 4,096 accumulator updates and ring median control. Mixed Yosys counts are 402 generic + 197 explicit cells for A and 3,033 + 203 for B, including counters and select logic. A full 16-bit three-sample median is not a 20-gate circuit. Size estimates exclude physical implementation overhead.

## Dirty-shot experiment

Model half-turn counts on consecutive windows of a spinning ring, with a 25 mV step in the second half of 10% of windows, 11 uniform subdivisions per half-turn and a two-reference ratio timestamp. Reject deviations greater than one half-turn from the previous three-count median. External jitter included. For 1,000,000 windows per corner, 99,514 disturbed per corner, results are as follows.

| Corner | Flagged | True hits | RX RMS before → after ps | 100-shot RMS before → after ps |
|---|---:|---:|---|---|
| FF |259|130|48.876 → 48.866|10.148 → 10.139|
| TT |403|210|57.897 → 57.884|10.780 → 10.767|
| SS |1|0|72.399 → 72.399|11.578 → 11.578|

Only about 9–16 half-turns occur per reference. The perturbation usually moves the count by less than one. Keep the flag as a gross fault indicator. Use repeated measurements and characterize fractional phase residuals before relying on brownout rejection. These estimates assume uniform phase bins, no metastability and correct wrap decoding. Calibrated per-bin data, Gray capture alignment, extracted feedback delays, mux skew and actual supply waveforms remain outstanding.
