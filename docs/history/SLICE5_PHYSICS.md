# Slice 5 timing comparison

The 32×8 baseline remains locked. Four-phase 8×8 is a feasibility study. Both have 256 steps of 65.1043 ps. No quadrature generator, trim bank or delay macro has been laid out.

## Direct Liberty samples

IHP-Open-PDK commit [e73adb4045731ddec21634146d536380057f6a26](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib). The input slew is 96.6 ps (20–80%). These are exact output rise / fall propagation delays in ps at two tabulated loads. Liberty describes characterized standard-cell arcs. Pin loading, wiring and slew propagation in a real chain can change them.

| Cell (sg13cmos5l_) | Load fF | FF 1.32 V −40 °C | TT 1.20 V 25 °C | SS 1.08 V 125 °C |
|---|---:|---:|---:|---:|
| buf_1 | 1 | 60.1077 / 60.9327 | 82.9743 / 85.4813 | 115.347 / 117.086 |
| buf_1 | 23.4 | 103.456 / 99.6018 | 149.228 / 142.136 | 217.906 / 208.118 |
| buf_16 | 1 | 69.9894 / 73.486 | 93.61 / 100.157 | 127.249 / 134.039 |
| buf_16 | 374.4 | 120.547 / 120.257 | 168.776 / 167.888 | 242.131 / 240.862 |
| buf_2 | 1 | 69.0468 / 70.6732 | 93.5084 / 97.3287 | 128.455 / 131.496 |
| buf_2 | 46.8 | 116.425 / 113.834 | 164.723 / 160.149 | 238.016 / 231.655 |
| buf_4 | 1 | 84.6345 / 72.7844 | 112.562 / 99.8451 | 154.922 / 133.902 |
| buf_4 | 93.6 | 136.311 / 117.643 | 189.354 / 165.055 | 272.791 / 237.756 |
| buf_8 | 1 | 69.8875 / 73.343 | 93.6785 / 100.198 | 127.783 / 134.451 |
| buf_8 | 187.2 | 119.33 / 119.32 | 167.695 / 166.951 | 241.232 / 240.299 |
| dlygate4sd1_1 | 1 | 103.249 / 121.981 | 149.291 / 174.188 | 222.411 / 253.611 |
| dlygate4sd1_1 | 23.4 | 146.507 / 158.995 | 216.143 / 229.275 | 326.765 / 343.848 |
| dlygate4sd2_1 | 1 | 143.58 / 163.601 | 203.445 / 230.811 | 300.884 / 336.288 |
| dlygate4sd2_1 | 23.4 | 187.566 / 205.975 | 271.336 / 292.912 | 407.371 / 436.408 |
| dlygate4sd3_1 | 1 | 272.995 / 282.128 | 385.669 / 402.075 | 584.101 / 612.777 |
| dlygate4sd3_1 | 23.4 | 323.46 / 335.524 | 463.611 / 480.173 | 708.591 / 737.94 |
| inv_1 | 1 | 27.0412 / 28.0729 | 39.8334 / 39.6842 | 55.53 / 54.7406 |
| inv_1 | 23.4 | 93.8057 / 89.3198 | 127.379 / 117.85 | 172.195 / 162.222 |
| inv_16 | 1 | 24.2253 / 25.8971 | 33.3817 / 34.6355 | 45.7284 / 46.0166 |
| inv_16 | 374.4 | 97.5123 / 93.2763 | 130.561 / 121.172 | 174.718 / 164.881 |
| inv_2 | 1 | 22.7369 / 23.946 | 33.6635 / 34.2181 | 47.4427 / 47.2555 |
| inv_2 | 46.8 | 93.539 / 89.1117 | 126.716 / 117.249 | 171.016 / 161.128 |
| inv_4 | 1 | 20.7675 / 22.1309 | 31.066 / 31.9803 | 44.3634 / 44.294 |
| inv_4 | 93.6 | 93.5329 / 89.5144 | 126.824 / 117.677 | 171.1 / 161.595 |
| inv_8 | 1 | 20.1291 / 21.5477 | 30.0496 / 31.0848 | 43.0777 / 43.0837 |
| inv_8 | 187.2 | 93.8637 / 89.7446 | 127.015 / 117.886 | 171.301 / 161.717 |

## Cell selection and trim demand

At 23.4 fF the candidate fine pair uses dlygate4sd1_1 minus buf_1. The coarse cell is dlygate4sd3_1. The coarse target is 520.8344 ps in both designs. The table shows the required additive correction per tap. A negative correction requires a quicker path or a slower complementary leg. A fixed pair cannot guarantee the required spacing across all corners. The raw eight-cell latency excludes reset, arbitration and encoding.

| Corner | Edge | Raw coarse ps | Coarse correction ps | Raw fine ps | Fine correction ps | Raw slow leg ns |
|---|---|---:|---:|---:|---:|---:|
| FF | rise | 323.4600 | +197.3744 | 43.0510 | +22.0533 | 1.1721 |
| FF | fall | 335.5240 | +185.3104 | 59.3932 | +5.7111 | 1.2720 |
| TT | rise | 463.6110 | +57.2234 | 66.9150 | -1.8107 | 1.7291 |
| TT | fall | 480.1730 | +40.6614 | 87.1390 | -22.0347 | 1.8342 |
| SS | rise | 708.5910 | -187.7566 | 108.8590 | -43.7547 | 2.6141 |
| SS | fall | 737.9400 | -217.1056 | 135.7300 | -70.6257 | 2.7508 |

## Static Monte Carlo

10,000 independent paths per row, 2% Gaussian mismatch per element. Raw failures count nonpositive fine increments or insufficient room for the eighth code inside any untrimmed coarse bin. They omit global span errors. Trimmed results assume an ideal common coarse gain and additive mean fine trim. Peak absolute DNL and INL use endpoint spacing in LSB. No individual tap trimming is assumed.

| Corner | Edge | Phases | Stages | Raw failures | After trim | DNL pk | INL pk | Raw p99.9 fine ns |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| FF | rise | 1 | 48 | 1920 | 0 | 0.759 | 2.115 | 1.1972 |
| FF | rise | 4 | 24 | 1099 | 0 | 0.730 | 0.999 | 1.1986 |
| FF | fall | 1 | 48 | 10000 | 0 | 0.793 | 1.975 | 1.2994 |
| FF | fall | 4 | 24 | 10000 | 0 | 0.706 | 1.110 | 1.3002 |
| TT | rise | 1 | 48 | 9529 | 0 | 0.775 | 1.992 | 1.7655 |
| TT | rise | 4 | 24 | 8844 | 0 | 0.714 | 1.019 | 1.7675 |
| TT | fall | 1 | 48 | 10000 | 0 | 0.834 | 1.920 | 1.8735 |
| TT | fall | 4 | 24 | 10000 | 0 | 0.766 | 1.107 | 1.8719 |
| SS | rise | 1 | 48 | 10000 | 0 | 0.856 | 2.093 | 2.6734 |
| SS | rise | 4 | 24 | 9998 | 0 | 0.751 | 1.298 | 2.6716 |
| SS | fall | 1 | 48 | 10000 | 0 | 0.943 | 2.026 | 2.8114 |
| SS | fall | 4 | 24 | 10000 | 1 | 1.004 | 1.217 | 2.8093 |

## Dynamic Monte Carlo

Each path has 100 shots at a fixed random phase. Single is first-shot RMS. Mean is total RMS error after 100 shots. Precision is pooled within-path standard deviation divided by ten. All are ps. Seed 12584273. Thermal jitter is 0.15 ps per traversed stage. The clock contributes 20 ps RMS. Delay scales by 1.5% per 10 mV of shared Gaussian ripple. These noise and mismatch inputs are assumptions.

- **base** uses 32 coarse stages and eight fine pairs, spanning 16.667 ns.
- **quad** reuses eight coarse stages and eight fine pairs over four ideal 4.167 ns sectors. Its 24-stage count excludes clock generation, phase selection, reference circuitry and calibration.
- **matched** applies 15% residual supply sensitivity to the local delay. This assumes equal signal and reference exposure.
- **pin-diff** subtracts timestamps on two independent quadrature paths with unrelated phases, common reference jitter, common supply noise and rail gains of 1 and 0.85. Different elapsed times prevent full cancellation. This requires two observations and extra path resources.
- **matched+20ps** adds independent 20 ps RMS phase-generator error to test sensitivity. This is a scenario, not an IHP specification.

A shared clock alone does not provide four accurate sub-cycle phases. Reuse requires a phase source, suitable steering and recovery time. A measured PVT trim range, parasitic extraction and post-layout simulation are needed before changing the target. A cell count cannot establish usable die area.

| Corner | Edge | mV | Mode | TDC single | Mean | Precision | DTC single | Mean | Precision |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| FF | rise | 5 | base | 81.97 | 25.31 | 7.73 | 82.35 | 31.53 | 7.52 |
| FF | rise | 10 | base | 151.54 | 28.94 | 14.61 | 152.35 | 33.94 | 14.64 |
| FF | rise | 5 | quad | 35.24 | 12.93 | 3.27 | 35.28 | 23.02 | 2.68 |
| FF | rise | 5 | matched | 30.57 | 12.99 | 2.75 | 30.30 | 22.93 | 2.02 |
| FF | rise | 5 | pin-diff | 34.36 | 17.93 | 2.92 | 34.52 | 32.18 | 1.21 |
| FF | rise | 5 | matched+20ps | 36.12 | 12.93 | 3.41 | 36.10 | 23.02 | 2.84 |
| FF | rise | 10 | quad | 47.19 | 13.38 | 4.48 | 47.37 | 23.26 | 4.10 |
| FF | rise | 10 | matched | 30.86 | 12.98 | 2.79 | 30.67 | 22.94 | 2.07 |
| FF | rise | 10 | pin-diff | 40.37 | 18.05 | 3.58 | 40.77 | 32.26 | 2.43 |
| FF | rise | 10 | matched+20ps | 36.64 | 12.82 | 3.44 | 36.47 | 23.04 | 2.88 |
| FF | fall | 5 | base | 79.84 | 25.75 | 7.66 | 79.82 | 31.54 | 7.45 |
| FF | fall | 10 | base | 146.20 | 29.43 | 14.48 | 146.92 | 33.99 | 14.49 |
| FF | fall | 5 | quad | 35.25 | 13.19 | 3.27 | 35.35 | 23.01 | 2.68 |
| FF | fall | 5 | matched | 30.68 | 13.28 | 2.75 | 30.66 | 22.96 | 2.02 |
| FF | fall | 5 | pin-diff | 34.31 | 18.41 | 2.92 | 34.36 | 32.25 | 1.22 |
| FF | fall | 5 | matched+20ps | 36.40 | 13.12 | 3.42 | 36.51 | 23.04 | 2.84 |
| FF | fall | 10 | quad | 46.52 | 13.54 | 4.49 | 46.79 | 23.20 | 4.09 |
| FF | fall | 10 | matched | 31.12 | 13.24 | 2.79 | 31.02 | 22.96 | 2.07 |
| FF | fall | 10 | pin-diff | 39.88 | 18.44 | 3.59 | 40.11 | 32.31 | 2.43 |
| FF | fall | 10 | matched+20ps | 36.73 | 13.11 | 3.44 | 36.79 | 23.09 | 2.88 |
| TT | rise | 5 | base | 80.93 | 26.29 | 7.74 | 81.12 | 32.40 | 7.54 |
| TT | rise | 10 | base | 147.67 | 30.05 | 14.64 | 148.94 | 34.89 | 14.67 |
| TT | rise | 5 | quad | 34.88 | 13.44 | 3.27 | 35.05 | 23.22 | 2.68 |
| TT | rise | 5 | matched | 30.08 | 13.52 | 2.75 | 30.34 | 23.14 | 2.02 |
| TT | rise | 5 | pin-diff | 34.41 | 18.69 | 2.93 | 34.55 | 32.69 | 1.21 |
| TT | rise | 5 | matched+20ps | 36.31 | 13.35 | 3.41 | 36.67 | 23.22 | 2.84 |
| TT | rise | 10 | quad | 46.67 | 13.77 | 4.49 | 46.60 | 23.45 | 4.09 |
| TT | rise | 10 | matched | 30.45 | 13.48 | 2.79 | 30.69 | 23.15 | 2.07 |
| TT | rise | 10 | pin-diff | 40.11 | 18.87 | 3.59 | 39.98 | 32.77 | 2.41 |
| TT | rise | 10 | matched+20ps | 36.84 | 13.37 | 3.45 | 36.50 | 23.21 | 2.88 |
| TT | fall | 5 | base | 80.30 | 25.74 | 7.70 | 81.09 | 31.83 | 7.50 |
| TT | fall | 10 | base | 146.90 | 29.35 | 14.54 | 149.08 | 34.21 | 14.60 |
| TT | fall | 5 | quad | 35.30 | 13.67 | 3.28 | 35.65 | 23.33 | 2.69 |
| TT | fall | 5 | matched | 30.38 | 13.73 | 2.76 | 30.59 | 23.27 | 2.02 |
| TT | fall | 5 | pin-diff | 34.98 | 19.01 | 2.93 | 34.97 | 32.59 | 1.22 |
| TT | fall | 5 | matched+20ps | 36.66 | 13.56 | 3.42 | 36.61 | 23.40 | 2.84 |
| TT | fall | 10 | quad | 47.13 | 13.95 | 4.50 | 47.64 | 23.53 | 4.11 |
| TT | fall | 10 | matched | 30.73 | 13.72 | 2.80 | 31.00 | 23.27 | 2.07 |
| TT | fall | 10 | pin-diff | 40.65 | 19.05 | 3.60 | 40.96 | 32.66 | 2.43 |
| TT | fall | 10 | matched+20ps | 36.58 | 13.54 | 3.45 | 36.85 | 23.38 | 2.89 |
| SS | rise | 5 | base | 80.57 | 26.37 | 7.64 | 80.65 | 33.03 | 7.41 |
| SS | rise | 10 | base | 146.17 | 29.77 | 14.41 | 147.39 | 35.35 | 14.42 |
| SS | rise | 5 | quad | 36.37 | 15.03 | 3.28 | 36.26 | 24.31 | 2.68 |
| SS | rise | 5 | matched | 31.18 | 15.13 | 2.76 | 31.62 | 24.24 | 2.02 |
| SS | rise | 5 | pin-diff | 36.17 | 21.14 | 2.94 | 36.26 | 34.23 | 1.21 |
| SS | rise | 5 | matched+20ps | 36.90 | 14.92 | 3.42 | 37.55 | 24.31 | 2.84 |
| SS | rise | 10 | quad | 47.72 | 15.20 | 4.50 | 47.74 | 24.52 | 4.09 |
| SS | rise | 10 | matched | 31.67 | 15.11 | 2.80 | 31.97 | 24.24 | 2.07 |
| SS | rise | 10 | pin-diff | 42.06 | 21.01 | 3.61 | 41.88 | 34.31 | 2.42 |
| SS | rise | 10 | matched+20ps | 37.82 | 14.91 | 3.46 | 37.81 | 24.33 | 2.88 |
| SS | fall | 5 | base | 80.78 | 26.63 | 7.66 | 80.69 | 32.95 | 7.44 |
| SS | fall | 10 | base | 146.43 | 29.75 | 14.46 | 147.81 | 35.14 | 14.46 |
| SS | fall | 5 | quad | 36.00 | 15.08 | 3.28 | 35.95 | 24.25 | 2.68 |
| SS | fall | 5 | matched | 31.75 | 15.24 | 2.76 | 31.43 | 24.19 | 2.02 |
| SS | fall | 5 | pin-diff | 36.27 | 21.25 | 2.95 | 36.07 | 34.21 | 1.20 |
| SS | fall | 5 | matched+20ps | 37.17 | 14.95 | 3.43 | 37.28 | 24.25 | 2.84 |
| SS | fall | 10 | quad | 47.39 | 15.26 | 4.50 | 47.34 | 24.45 | 4.09 |
| SS | fall | 10 | matched | 31.94 | 15.19 | 2.80 | 31.75 | 24.19 | 2.07 |
| SS | fall | 10 | pin-diff | 41.52 | 21.12 | 3.61 | 41.38 | 34.27 | 2.40 |
| SS | fall | 10 | matched+20ps | 37.64 | 14.95 | 3.46 | 37.39 | 24.26 | 2.88 |
