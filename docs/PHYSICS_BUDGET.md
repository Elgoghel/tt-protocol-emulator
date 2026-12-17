# Sub-cycle timing budget | SG13CMOS5L

**Design decision** — Keep 32×16 as the minimum-stage 512-code experiment. Budget a correction for each coarse sector before relying on monotonicity. Use 32×8 at 256 codes as the lower-risk baseline. All figures are numerical predictions under supplied assumptions. No device models, extracted interconnect or measured silicon were used.

R=512 has no candidate clearing every SS screen. R=256 selects 32×8 with S=48 under the SS screen. The screen rejects a nominal or sampled SS timeout at 10 mV, a sub-buffer coarse pitch, any raw pair failure in the sample, or a nonpositive signed bin. It minimizes S and breaks ties on 100-edge TDC error. Zero failures in 10,000 trials gives an approximate one-sided 95% upper bound of 0.030% for that modeled event.

## Decision numbers

- **Latency** — 32×16 takes 4.361 ns at SS, leaving 12.306 ns before other overhead. Its sampled 99.9th percentile at 10 mV is 4.576 ns. The slow leg has 16 physical buffers. The two legs run in parallel.
- **Monotonicity** — At SS, one untrimmed pair has 3.70 ppm probability of a nonpositive differential. Across the complete globally trimmed code map, 941/10,000 trials (9.41%, approximate sampling uncertainty ±0.57 percentage points at 95%) have a nonpositive bin. A short coarse interval can be exhausted before its last fine code. The two probabilities answer different questions.
- **Trade-off** — 64×8 costs 80 stages versus 64 and has 29/10,000 SS reversals. Its coarse pitch of 260.42 ps leaves only 20.42 ps above a 240 ps SS buffer. With ideal sector-specific fine span scaling, the same 32×16 trials show 1 reversal(s). Such scaling requires additional circuitry or a different encoding. A timestamp lookup alone cannot restore an inaccessible code.
- **Precision** — 32×16 at SS and 10 mV gives 146.05 ps single-shot TDC error, 29.93 ps error after averaging 100 measurements and 14.36 ps repeatability of the mean. The corresponding DTC figures are 147.17, 31.91 and 14.49 ps. The nominal 32.552 ps step describes resolution.
- **Loopback** — On the same SS path, 1801.2 ps RMS static skew becomes 130.67 ps single-shot residual at 10 mV. At 5 mV it is 68.68 ps and with no ripple it is 22.60 ps. The offset estimate absorbs local converter bias. Retest across phase, temperature and load before transferring that correction to another edge.

## Slow-corner comparison

RMS5 and RMS10 are single-shot TDC errors in ps at 5 and 10 mV. The last two metrics are 100-edge total error and repeatability at 10 mV, in ps. DNL and INL are maximum absolute signed-map deviations in LSB across every code and trial. REV% is the percentage of dies with any nonpositive width. PAIR means a raw nonpositive differential occurred. TIME means nominal fine latency exceeds the clock budget. TAIL means a sampled timeout despite a nominal pass. PITCH means a coarse stage faster than the assumed SS buffer would be required without interpolation.

```text
R    Nc   Nf    S   SS ns    P(pair)    REV%  DNLpk  INLpk   RMS5  RMS10  avg100  prec100  Flags
512    1  512 1025 139.547   3.70e-06    0.24   1.18  10.97  100.8  159.8    67.7    14.46  TIME,REV,PAIR
512    2  256  514  69.773   3.70e-06   77.58  13.33  17.23  121.3  171.6    95.5    14.41  TIME,REV,PAIR
512    4  128  260  34.887   3.70e-06   92.71   9.84  12.80  107.3  165.4    74.1    14.42  TIME,REV,PAIR
512    8   64  136  17.443   3.70e-06   90.62   5.38   9.16   92.1  154.9    54.2    14.43  TIME,REV,PAIR
512   16   32   80   8.722   3.70e-06   61.74   2.98   6.38   84.1  148.4    40.3    14.49  REV
512   32   16   64   4.361   3.70e-06    9.41   1.78   4.86   79.5  146.0    29.9    14.36  REV,PAIR
512   64    8   80   2.180   3.70e-06    0.29   1.24   3.13   78.5  147.8    24.1    14.44  REV,PAIR
512  128    4  136   1.090   3.70e-06    0.00   0.99   2.28   76.2  145.5    20.4    14.40  PITCH
512  256    2  260   0.545   3.70e-06    0.00   0.70   1.67   75.3  143.9    18.6    14.43  PITCH
512  512    1  514   0.273   3.70e-06    0.00   0.10   1.05   77.3  148.2    17.4    14.50  PITCH
256    1  256  513  78.107   2.52e-17    0.00   0.68   3.79   91.1  153.3    52.6    14.55  TIME
256    2  128  258  39.053   2.52e-17   58.80   8.02   8.48  120.4  174.0    92.2    14.59  TIME,REV
256    4   64  132  19.527   2.52e-17   65.15   4.36   6.53  105.1  163.4    71.7    14.54  TIME,REV
256    8   32   72   9.763   2.52e-17   36.11   2.66   4.30   90.9  152.2    52.3    14.43  REV
256   16   16   48   4.882   2.52e-17    1.90   1.47   2.96   84.3  148.9    38.8    14.58  REV
256   32    8   48   2.441   2.52e-17    0.00   0.91   2.18   80.2  145.6    29.7    14.48  screen pass
256   64    4   72   1.220   2.52e-17    0.00   0.58   1.81   78.7  146.4    24.1    14.53  screen pass
256  128    2  132   0.610   2.52e-17    0.00   0.44   1.15   77.9  145.8    20.5    14.52  PITCH
256  256    1  258   0.305   2.52e-17    0.00   0.11   0.69   75.9  142.2    18.6    14.48  PITCH
```

## Model and interpretation

Run `python model/tdc_physics_opt.py` with NumPy (this run used 2.5.4). Seed 12584273, 10,000 independent mismatch draws per topology and corner. Each draw keeps the same uniformly chosen phase and static transfer map for 100 edges. Both ripple sweeps use the same phase and shot-noise draws for the timing errors. Timing units are ps unless stated.

| Input | Assumption |
| --- | --- |
| Technology and supply | IHP SG13CMOS5L, 130 nm, 1.2 V nominal |
| Reference | 60 MHz, T = 16,666.7 ps, RP2350 reference jitter 20 ps RMS once per edge |
| Buffer delay | FF 85, TT 140, SS 240 |
| Mismatch | Independent Gaussian 2% relative per buffer, fixed for each die |
| Thermal jitter | 0.15 ps RMS per traversed stage, independent |
| Supply | 1.5% fractional delay change per 10 mV, shared across the path for one edge, independent between edges |
| Resolution | T/R = 32.55215 ps at 512, 65.10430 ps at 256 |

All factor pairs satisfy Nc × Nf = R. S = Nc + 2Nf counts delay elements only. The continuous minimum is Nc = √(2R). For 256, 16×16 and 32×8 tie at 48 stages. The pure Vernier case counts one reference stage as specified.

**Latency and raw probability.** The supplied buffer delay τ is the fast Vernier leg. The slow leg is τ + q for q = T/R. The fine bound Nf(τ + q) is more conservative than Nfτ. A one-buffer fast leg is an assumption. The raw differential has standard deviation 0.02√(τ² + (τ + q)²). P(pair) = Φ(−q/σ), P(any) = 1 − (1 − P(pair))^Nf. These are static, pre-trim Gaussian tails. The thermal and common supply terms enter dynamic measurements separately. A common positive scale preserves the sign. The timing samples use slow-leg mismatch, supply variation and √Nf accumulated thermal jitter. Comparator, launch, reset, encoder, routing and coarse latency are excluded.

**Static transfer.** An ideal DLL rescales the coarse delays to sum to T. Each coarse stage has 2% effective mismatch before scaling. The fine line is reused and receives a single additive mean trim to span T/Nc. Code (i,j) starts at coarse prefix i plus fine prefix j. Include endpoints 0 and T. DNL = signed width/q − 1. INL = actual edge/q − ideal code. Reversals remain visible. For TDC decoding a coarse-first first-crossing rule skips unreachable codes and saturates at sector end. DTC uses the requested edge even when ordering fails. Reversal statistics measure signed physical spacing, not negative histogram counts. The ideal sector trim column instead rescales the fine line to each coarse interval. Peak means worst observed, with no claim of a finite Gaussian worst case.

**Dynamic errors.** Each edge applies untracked common ripple to the entire elapsed delay. At 10 mV, the first-order RMS scale error for uniform phase alone is 144.3 ps. A measured DLL transfer function and ripple spectrum could change this substantially. Thermal variance uses the nominal path length i + 2j. The TDC quantizes noisy phase into the actual bins and reports nominal centers with period unwrapping. DTC rounds to the nearest nominal edge and perturbs that tap. The first shot, the 100-shot average and the pooled within-die standard deviation divided by ten are reported separately. Quantization and mismatch are never blindly divided by ten. Correlated inter-edge noise would reduce averaging gains.

**References.** The [CMOS TDC review](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/joe.2014.0044) describes Vernier delay differences. [Analog Devices](https://www.analog.com/en/resources/technical-articles/inldnl-measurements-for-high-speed-analog-to-digital-converters-adcs.html) describes endpoint linearity. Numerical process and jitter inputs came from the design brief and still need characterization.

## Loopback validation

Draw a zero-mean Gaussian static offset with 1,800 ps RMS around a known T/2 path. Average 100 calibration edges, round the inferred correction to q/256, then validate against 100 fresh edges on that same path. The last column uses integer-LSB correction instead. All columns after ripple are RMS ps. Offset error is the error in estimating physical skew. Bare is the converter error with exact geometric skew removed. A measured correction also absorbs local transfer bias. An ideal launch is assumed, so this excludes extra DTC launch jitter. One round trip cannot separate outbound and inbound contributions.

| R | Nc×Nf | Corner | mV | Input | Offset error | Bare | Corrected 1 | Corrected 100 | Integer 1 |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 32×16 | FF | 0 | 1801.20 | 29.33 | 36.40 | 22.08 | 3.17 | 23.99 |
| 512 | 32×16 | FF | 5 | 1801.20 | 29.91 | 73.37 | 67.39 | 9.57 | 67.95 |
| 512 | 32×16 | FF | 10 | 1801.20 | 31.71 | 134.42 | 131.95 | 18.63 | 132.27 |
| 512 | 32×16 | TT | 0 | 1801.20 | 29.87 | 37.03 | 22.53 | 3.14 | 24.55 |
| 512 | 32×16 | TT | 5 | 1801.20 | 30.41 | 74.55 | 68.73 | 9.66 | 69.25 |
| 512 | 32×16 | TT | 10 | 1801.20 | 32.08 | 133.18 | 130.44 | 18.52 | 130.83 |
| 512 | 32×16 | SS | 0 | 1801.20 | 30.72 | 37.94 | 22.60 | 3.17 | 24.37 |
| 512 | 32×16 | SS | 5 | 1801.20 | 30.82 | 75.01 | 68.68 | 9.65 | 69.24 |
| 512 | 32×16 | SS | 10 | 1801.20 | 32.31 | 133.68 | 130.67 | 18.53 | 131.02 |
| 256 | 16×16 | FF | 0 | 1801.20 | 41.49 | 50.07 | 27.67 | 3.85 | 34.45 |
| 256 | 16×16 | FF | 5 | 1801.20 | 41.68 | 80.55 | 69.90 | 9.77 | 72.34 |
| 256 | 16×16 | FF | 10 | 1801.20 | 43.17 | 136.48 | 130.46 | 18.74 | 131.53 |
| 256 | 16×16 | TT | 0 | 1801.20 | 41.57 | 49.82 | 27.93 | 3.88 | 34.57 |
| 256 | 16×16 | TT | 5 | 1801.20 | 41.69 | 81.46 | 70.66 | 9.92 | 73.20 |
| 256 | 16×16 | TT | 10 | 1801.20 | 43.00 | 137.79 | 131.68 | 18.52 | 132.68 |
| 256 | 16×16 | SS | 0 | 1801.20 | 42.74 | 50.85 | 28.14 | 3.88 | 34.89 |
| 256 | 16×16 | SS | 5 | 1801.20 | 42.86 | 81.18 | 69.54 | 9.90 | 71.94 |
| 256 | 16×16 | SS | 10 | 1801.20 | 44.10 | 138.80 | 132.94 | 18.70 | 134.35 |
| 256 | 32×8 | FF | 0 | 1801.20 | 29.44 | 40.72 | 27.51 | 3.92 | 34.51 |
| 256 | 32×8 | FF | 5 | 1801.20 | 29.83 | 75.88 | 70.37 | 9.86 | 72.91 |
| 256 | 32×8 | FF | 10 | 1801.20 | 31.79 | 132.06 | 129.26 | 18.61 | 130.36 |
| 256 | 32×8 | TT | 0 | 1801.20 | 29.26 | 39.74 | 27.68 | 3.86 | 34.62 |
| 256 | 32×8 | TT | 5 | 1801.20 | 29.68 | 76.22 | 70.58 | 9.91 | 73.15 |
| 256 | 32×8 | TT | 10 | 1801.20 | 31.57 | 132.74 | 131.11 | 18.65 | 132.59 |
| 256 | 32×8 | SS | 0 | 1801.20 | 30.10 | 40.65 | 27.43 | 3.92 | 34.51 |
| 256 | 32×8 | SS | 5 | 1801.20 | 30.31 | 75.98 | 70.32 | 9.93 | 72.98 |
| 256 | 32×8 | SS | 10 | 1801.20 | 32.02 | 134.46 | 132.15 | 18.68 | 133.63 |

## Static and timing sweep

Pair and any are analytical probabilities. Raw counts nonpositive untrimmed pairs out of 10,000 × Nf. REV and Trim count affected dies out of 10,000 with global and ideal sector-specific fine span respectively. Each timing column is in ns. Late counts conversions meeting or exceeding one clock.

| R | Nc×Nf | Corner | S | Fine | Pair | Any | Raw | REV | Trim | DNL | INL | P99.9 5mV | Late | P99.9 10mV | Late |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 512 | 1×512 | FF | 1025 | 60.187 | 1.627e-29 | 8.332e-27 | 0 | 0 | 0 | 0.452 | 4.240 | 61.598 | 10000 | 62.991 | 10000 |
| 512 | 1×512 | TT | 1025 | 88.347 | 1.196e-13 | 6.122e-11 | 0 | 0 | 0 | 0.708 | 6.986 | 90.433 | 10000 | 92.479 | 10000 |
| 512 | 1×512 | SS | 1025 | 139.547 | 3.701e-06 | 1.893e-03 | 22 | 24 | 24 | 1.182 | 10.973 | 142.715 | 10000 | 145.879 | 10000 |
| 512 | 2×256 | FF | 514 | 30.093 | 1.627e-29 | 4.166e-27 | 0 | 7823 | 0 | 15.336 | 15.814 | 30.814 | 10000 | 31.559 | 10000 |
| 512 | 2×256 | TT | 514 | 44.173 | 1.196e-13 | 3.061e-11 | 0 | 7942 | 0 | 14.561 | 15.736 | 45.174 | 10000 | 46.112 | 10000 |
| 512 | 2×256 | SS | 514 | 69.773 | 3.701e-06 | 9.470e-04 | 9 | 7758 | 7 | 13.331 | 17.227 | 71.398 | 10000 | 72.927 | 10000 |
| 512 | 4×128 | FF | 260 | 15.047 | 1.627e-29 | 2.083e-27 | 0 | 9254 | 0 | 10.588 | 12.805 | 15.400 | 0 | 15.746 | 0 |
| 512 | 4×128 | TT | 260 | 22.087 | 1.196e-13 | 1.531e-11 | 0 | 9301 | 0 | 10.387 | 11.385 | 22.598 | 10000 | 23.104 | 10000 |
| 512 | 4×128 | SS | 260 | 34.887 | 3.701e-06 | 4.736e-04 | 9 | 9271 | 7 | 9.840 | 12.799 | 35.678 | 10000 | 36.494 | 10000 |
| 512 | 8×64 | FF | 136 | 7.523 | 1.627e-29 | 1.042e-27 | 0 | 9220 | 0 | 5.221 | 8.488 | 7.715 | 0 | 7.891 | 0 |
| 512 | 8×64 | TT | 136 | 11.043 | 1.196e-13 | 7.653e-12 | 0 | 9210 | 0 | 5.079 | 8.553 | 11.313 | 0 | 11.556 | 0 |
| 512 | 8×64 | SS | 136 | 17.443 | 3.701e-06 | 2.368e-04 | 4 | 9062 | 2 | 5.380 | 9.160 | 17.874 | 10000 | 18.276 | 9978 |
| 512 | 16×32 | FF | 80 | 3.762 | 1.627e-29 | 5.208e-28 | 0 | 6190 | 0 | 2.706 | 5.842 | 3.855 | 0 | 3.939 | 0 |
| 512 | 16×32 | TT | 80 | 5.522 | 1.196e-13 | 3.826e-12 | 0 | 6208 | 0 | 2.910 | 5.885 | 5.662 | 0 | 5.774 | 0 |
| 512 | 16×32 | SS | 80 | 8.722 | 3.701e-06 | 1.184e-04 | 0 | 6174 | 0 | 2.981 | 6.381 | 8.941 | 0 | 9.141 | 0 |
| 512 | 32×16 | FF | 64 | 1.881 | 1.627e-29 | 2.604e-28 | 0 | 350 | 0 | 1.518 | 4.355 | 1.933 | 0 | 1.974 | 0 |
| 512 | 32×16 | TT | 64 | 2.761 | 1.196e-13 | 1.913e-12 | 0 | 487 | 0 | 1.575 | 4.663 | 2.839 | 0 | 2.896 | 0 |
| 512 | 32×16 | SS | 64 | 4.361 | 3.701e-06 | 5.921e-05 | 1 | 941 | 1 | 1.782 | 4.858 | 4.484 | 0 | 4.576 | 0 |
| 512 | 64×8 | FF | 80 | 0.940 | 1.627e-29 | 1.302e-28 | 0 | 0 | 0 | 0.845 | 2.804 | 0.971 | 0 | 0.990 | 0 |
| 512 | 64×8 | TT | 80 | 1.380 | 1.196e-13 | 9.566e-13 | 0 | 0 | 0 | 1.025 | 2.743 | 1.426 | 0 | 1.455 | 0 |
| 512 | 64×8 | SS | 80 | 2.180 | 3.701e-06 | 2.961e-05 | 2 | 29 | 0 | 1.239 | 3.127 | 2.249 | 0 | 2.293 | 0 |
| 512 | 128×4 | FF | 136 | 0.470 | 1.627e-29 | 6.510e-29 | 0 | 0 | 0 | 0.531 | 2.009 | 0.488 | 0 | 0.496 | 0 |
| 512 | 128×4 | TT | 136 | 0.690 | 1.196e-13 | 4.783e-13 | 0 | 0 | 0 | 0.660 | 1.942 | 0.717 | 0 | 0.730 | 0 |
| 512 | 128×4 | SS | 136 | 1.090 | 3.701e-06 | 1.480e-05 | 0 | 0 | 0 | 0.993 | 2.276 | 1.136 | 0 | 1.155 | 0 |
| 512 | 256×2 | FF | 260 | 0.235 | 1.627e-29 | 3.255e-29 | 0 | 0 | 0 | 0.366 | 1.355 | 0.246 | 0 | 0.250 | 0 |
| 512 | 256×2 | TT | 260 | 0.345 | 1.196e-13 | 2.391e-13 | 0 | 0 | 0 | 0.505 | 1.450 | 0.362 | 0 | 0.368 | 0 |
| 512 | 256×2 | SS | 260 | 0.545 | 3.701e-06 | 7.402e-06 | 0 | 0 | 0 | 0.701 | 1.671 | 0.571 | 0 | 0.579 | 0 |
| 512 | 512×1 | FF | 514 | 0.118 | 1.627e-29 | 1.627e-29 | 0 | 0 | 0 | 0.110 | 1.026 | 0.125 | 0 | 0.127 | 0 |
| 512 | 512×1 | TT | 514 | 0.173 | 1.196e-13 | 1.196e-13 | 0 | 0 | 0 | 0.122 | 0.963 | 0.184 | 0 | 0.186 | 0 |
| 512 | 512×1 | SS | 514 | 0.273 | 3.701e-06 | 3.701e-06 | 0 | 0 | 0 | 0.102 | 1.047 | 0.291 | 0 | 0.294 | 0 |
| 256 | 1×256 | FF | 513 | 38.427 | 9.915e-80 | 2.538e-77 | 0 | 0 | 0 | 0.286 | 2.107 | 39.333 | 10000 | 40.223 | 10000 |
| 256 | 1×256 | TT | 513 | 52.507 | 1.473e-39 | 3.772e-37 | 0 | 0 | 0 | 0.367 | 2.623 | 53.764 | 10000 | 54.981 | 10000 |
| 256 | 1×256 | SS | 513 | 78.107 | 2.521e-17 | 6.454e-15 | 0 | 0 | 0 | 0.681 | 3.791 | 79.896 | 10000 | 81.678 | 10000 |
| 256 | 2×128 | FF | 258 | 19.213 | 9.915e-80 | 1.269e-77 | 0 | 5771 | 0 | 7.668 | 7.799 | 19.683 | 10000 | 20.108 | 10000 |
| 256 | 2×128 | TT | 258 | 26.253 | 1.473e-39 | 1.886e-37 | 0 | 5871 | 0 | 7.968 | 8.431 | 26.911 | 10000 | 27.523 | 10000 |
| 256 | 2×128 | SS | 258 | 39.053 | 2.521e-17 | 3.227e-15 | 0 | 5880 | 0 | 8.017 | 8.481 | 39.969 | 10000 | 40.825 | 10000 |
| 256 | 4×64 | FF | 132 | 9.607 | 9.915e-80 | 6.345e-78 | 0 | 6546 | 0 | 4.577 | 5.321 | 9.835 | 0 | 10.053 | 0 |
| 256 | 4×64 | TT | 132 | 13.127 | 1.473e-39 | 9.429e-38 | 0 | 6543 | 0 | 4.423 | 5.317 | 13.449 | 0 | 13.741 | 0 |
| 256 | 4×64 | SS | 132 | 19.527 | 2.521e-17 | 1.614e-15 | 0 | 6515 | 0 | 4.356 | 6.528 | 19.991 | 10000 | 20.420 | 10000 |
| 256 | 8×32 | FF | 72 | 4.803 | 9.915e-80 | 3.173e-78 | 0 | 3547 | 0 | 2.999 | 3.797 | 4.930 | 0 | 5.041 | 0 |
| 256 | 8×32 | TT | 72 | 6.563 | 1.473e-39 | 4.714e-38 | 0 | 3552 | 0 | 2.573 | 4.118 | 6.728 | 0 | 6.869 | 0 |
| 256 | 8×32 | SS | 72 | 9.763 | 2.521e-17 | 8.068e-16 | 0 | 3611 | 0 | 2.664 | 4.296 | 10.012 | 0 | 10.230 | 0 |
| 256 | 16×16 | FF | 48 | 2.402 | 9.915e-80 | 1.586e-78 | 0 | 119 | 0 | 1.532 | 2.706 | 2.470 | 0 | 2.522 | 0 |
| 256 | 16×16 | TT | 48 | 3.282 | 1.473e-39 | 2.357e-38 | 0 | 146 | 0 | 1.457 | 3.219 | 3.370 | 0 | 3.438 | 0 |
| 256 | 16×16 | SS | 48 | 4.882 | 2.521e-17 | 4.034e-16 | 0 | 190 | 0 | 1.473 | 2.960 | 5.020 | 0 | 5.114 | 0 |
| 256 | 32×8 | FF | 48 | 1.201 | 9.915e-80 | 7.932e-79 | 0 | 0 | 0 | 0.760 | 2.012 | 1.239 | 0 | 1.261 | 0 |
| 256 | 32×8 | TT | 48 | 1.641 | 1.473e-39 | 1.179e-38 | 0 | 0 | 0 | 0.886 | 1.993 | 1.693 | 0 | 1.728 | 0 |
| 256 | 32×8 | SS | 48 | 2.441 | 2.521e-17 | 2.017e-16 | 0 | 0 | 0 | 0.907 | 2.175 | 2.517 | 0 | 2.566 | 0 |
| 256 | 64×4 | FF | 72 | 0.600 | 9.915e-80 | 3.966e-79 | 0 | 0 | 0 | 0.457 | 1.440 | 0.625 | 0 | 0.634 | 0 |
| 256 | 64×4 | TT | 72 | 0.820 | 1.473e-39 | 5.893e-39 | 0 | 0 | 0 | 0.482 | 1.326 | 0.852 | 0 | 0.865 | 0 |
| 256 | 64×4 | SS | 72 | 1.220 | 2.521e-17 | 1.008e-16 | 0 | 0 | 0 | 0.583 | 1.807 | 1.269 | 0 | 1.290 | 0 |
| 256 | 128×2 | FF | 132 | 0.300 | 9.915e-80 | 1.983e-79 | 0 | 0 | 0 | 0.296 | 1.008 | 0.315 | 0 | 0.319 | 0 |
| 256 | 128×2 | TT | 132 | 0.410 | 1.473e-39 | 2.947e-39 | 0 | 0 | 0 | 0.316 | 1.179 | 0.431 | 0 | 0.437 | 0 |
| 256 | 128×2 | SS | 132 | 0.610 | 2.521e-17 | 5.042e-17 | 0 | 0 | 0 | 0.441 | 1.150 | 0.640 | 0 | 0.650 | 0 |
| 256 | 256×1 | FF | 258 | 0.150 | 9.915e-80 | 9.915e-80 | 0 | 0 | 0 | 0.106 | 0.704 | 0.160 | 0 | 0.162 | 0 |
| 256 | 256×1 | TT | 258 | 0.205 | 1.473e-39 | 1.473e-39 | 0 | 0 | 0 | 0.105 | 0.745 | 0.219 | 0 | 0.222 | 0 |
| 256 | 256×1 | SS | 258 | 0.305 | 2.521e-17 | 2.521e-17 | 0 | 0 | 0 | 0.110 | 0.687 | 0.326 | 0 | 0.329 | 0 |

## Dynamic sweep

All errors are RMS ps. Mean is the total error of the average. Precision measures the repeatability of that average across noise realizations.

| R | Nc×Nf | Corner | mV | TDC 1 | TDC mean | TDC precision | DTC 1 | DTC mean | DTC precision |
|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 1×512 | FF | 5 | 79.35 | 27.99 | 7.48 | 79.78 | 29.60 | 7.48 |
| 512 | 1×512 | FF | 10 | 145.81 | 31.20 | 14.36 | 147.24 | 32.09 | 14.54 |
| 512 | 1×512 | TT | 5 | 84.81 | 41.16 | 7.53 | 85.69 | 42.51 | 7.51 |
| 512 | 1×512 | TT | 10 | 149.15 | 43.27 | 14.44 | 151.39 | 44.31 | 14.60 |
| 512 | 1×512 | SS | 5 | 100.78 | 66.61 | 7.55 | 100.45 | 67.52 | 7.51 |
| 512 | 1×512 | SS | 10 | 159.78 | 67.71 | 14.46 | 160.88 | 68.67 | 14.60 |
| 512 | 2×256 | FF | 5 | 112.82 | 83.88 | 7.50 | 113.53 | 85.01 | 7.45 |
| 512 | 2×256 | FF | 10 | 166.89 | 84.51 | 14.37 | 168.95 | 85.89 | 14.49 |
| 512 | 2×256 | TT | 5 | 116.74 | 88.79 | 7.50 | 117.49 | 89.49 | 7.47 |
| 512 | 2×256 | TT | 10 | 170.24 | 89.35 | 14.38 | 172.11 | 90.35 | 14.53 |
| 512 | 2×256 | SS | 5 | 121.25 | 95.23 | 7.51 | 122.56 | 97.05 | 7.48 |
| 512 | 2×256 | SS | 10 | 171.63 | 95.47 | 14.41 | 174.13 | 97.85 | 14.54 |
| 512 | 4×128 | FF | 5 | 100.77 | 66.94 | 7.51 | 101.50 | 67.87 | 7.48 |
| 512 | 4×128 | FF | 10 | 159.90 | 68.12 | 14.42 | 162.54 | 69.07 | 14.56 |
| 512 | 4×128 | TT | 5 | 103.01 | 69.23 | 7.51 | 103.17 | 70.46 | 7.46 |
| 512 | 4×128 | TT | 10 | 161.79 | 70.07 | 14.41 | 162.65 | 71.51 | 14.52 |
| 512 | 4×128 | SS | 5 | 107.27 | 73.53 | 7.54 | 107.54 | 75.15 | 7.47 |
| 512 | 4×128 | SS | 10 | 165.35 | 74.07 | 14.42 | 166.73 | 76.03 | 14.53 |
| 512 | 8×64 | FF | 5 | 88.80 | 48.96 | 7.56 | 88.90 | 50.04 | 7.52 |
| 512 | 8×64 | FF | 10 | 151.67 | 50.60 | 14.50 | 152.91 | 51.53 | 14.63 |
| 512 | 8×64 | TT | 5 | 91.34 | 50.47 | 7.57 | 92.22 | 52.09 | 7.55 |
| 512 | 8×64 | TT | 10 | 154.75 | 52.11 | 14.52 | 156.96 | 53.73 | 14.68 |
| 512 | 8×64 | SS | 5 | 92.06 | 53.11 | 7.54 | 92.70 | 54.72 | 7.48 |
| 512 | 8×64 | SS | 10 | 154.90 | 54.23 | 14.43 | 156.75 | 56.13 | 14.55 |
| 512 | 16×32 | FF | 5 | 82.71 | 35.06 | 7.48 | 83.41 | 36.47 | 7.46 |
| 512 | 16×32 | FF | 10 | 148.54 | 37.50 | 14.36 | 150.61 | 38.59 | 14.51 |
| 512 | 16×32 | TT | 5 | 83.24 | 36.05 | 7.54 | 83.67 | 37.54 | 7.52 |
| 512 | 16×32 | TT | 10 | 149.02 | 38.28 | 14.46 | 151.32 | 39.45 | 14.64 |
| 512 | 16×32 | SS | 5 | 84.06 | 38.34 | 7.56 | 84.12 | 40.14 | 7.50 |
| 512 | 16×32 | SS | 10 | 148.38 | 40.25 | 14.49 | 150.02 | 42.02 | 14.59 |
| 512 | 32×16 | FF | 5 | 78.19 | 25.51 | 7.48 | 78.97 | 27.38 | 7.47 |
| 512 | 32×16 | FF | 10 | 144.83 | 28.92 | 14.37 | 147.00 | 29.96 | 14.53 |
| 512 | 32×16 | TT | 5 | 78.22 | 26.01 | 7.47 | 79.75 | 27.74 | 7.43 |
| 512 | 32×16 | TT | 10 | 145.16 | 29.15 | 14.32 | 147.94 | 30.34 | 14.46 |
| 512 | 32×16 | SS | 5 | 79.52 | 26.87 | 7.50 | 79.42 | 29.41 | 7.45 |
| 512 | 32×16 | SS | 10 | 146.05 | 29.93 | 14.36 | 147.17 | 31.91 | 14.49 |
| 512 | 64×8 | FF | 5 | 75.51 | 19.11 | 7.46 | 76.54 | 21.33 | 7.45 |
| 512 | 64×8 | FF | 10 | 141.87 | 23.76 | 14.33 | 144.52 | 24.76 | 14.49 |
| 512 | 64×8 | TT | 5 | 77.49 | 19.09 | 7.52 | 77.88 | 21.68 | 7.50 |
| 512 | 64×8 | TT | 10 | 145.91 | 23.72 | 14.43 | 148.23 | 25.15 | 14.59 |
| 512 | 64×8 | SS | 5 | 78.52 | 19.61 | 7.53 | 78.19 | 22.35 | 7.49 |
| 512 | 64×8 | SS | 10 | 147.76 | 24.06 | 14.44 | 148.45 | 25.64 | 14.58 |
| 512 | 128×4 | FF | 5 | 76.11 | 14.37 | 7.50 | 77.22 | 16.99 | 7.49 |
| 512 | 128×4 | FF | 10 | 145.18 | 20.13 | 14.40 | 147.91 | 21.06 | 14.58 |
| 512 | 128×4 | TT | 5 | 76.35 | 14.64 | 7.52 | 76.87 | 17.29 | 7.50 |
| 512 | 128×4 | TT | 10 | 145.40 | 20.29 | 14.44 | 147.36 | 21.34 | 14.59 |
| 512 | 128×4 | SS | 5 | 76.21 | 14.83 | 7.50 | 76.48 | 17.94 | 7.48 |
| 512 | 128×4 | SS | 10 | 145.51 | 20.36 | 14.40 | 146.69 | 21.87 | 14.54 |
| 512 | 256×2 | FF | 5 | 74.19 | 11.54 | 7.47 | 74.61 | 14.80 | 7.45 |
| 512 | 256×2 | FF | 10 | 141.90 | 17.99 | 14.35 | 143.29 | 19.33 | 14.49 |
| 512 | 256×2 | TT | 5 | 75.49 | 11.61 | 7.52 | 75.74 | 14.78 | 7.50 |
| 512 | 256×2 | TT | 10 | 144.57 | 18.02 | 14.44 | 145.87 | 19.24 | 14.59 |
| 512 | 256×2 | SS | 5 | 75.27 | 12.01 | 7.51 | 75.38 | 15.11 | 7.50 |
| 512 | 256×2 | SS | 10 | 143.88 | 18.61 | 14.43 | 145.17 | 19.66 | 14.59 |
| 512 | 512×1 | FF | 5 | 74.77 | 9.85 | 7.50 | 75.11 | 13.43 | 7.49 |
| 512 | 512×1 | FF | 10 | 143.14 | 16.96 | 14.40 | 144.99 | 18.24 | 14.56 |
| 512 | 512×1 | TT | 5 | 76.13 | 9.99 | 7.50 | 76.60 | 13.65 | 7.49 |
| 512 | 512×1 | TT | 10 | 145.76 | 17.20 | 14.42 | 147.68 | 18.60 | 14.56 |
| 512 | 512×1 | SS | 5 | 77.32 | 10.03 | 7.55 | 77.43 | 13.66 | 7.54 |
| 512 | 512×1 | SS | 10 | 148.24 | 17.39 | 14.50 | 149.98 | 18.70 | 14.67 |
| 256 | 1×256 | FF | 5 | 80.83 | 23.94 | 7.71 | 81.03 | 30.40 | 7.53 |
| 256 | 1×256 | FF | 10 | 149.13 | 27.74 | 14.58 | 150.23 | 32.99 | 14.64 |
| 256 | 1×256 | TT | 5 | 83.57 | 32.97 | 7.74 | 85.10 | 38.14 | 7.55 |
| 256 | 1×256 | TT | 10 | 150.24 | 35.74 | 14.61 | 152.96 | 40.11 | 14.70 |
| 256 | 1×256 | SS | 5 | 91.12 | 50.86 | 7.71 | 92.34 | 54.14 | 7.51 |
| 256 | 1×256 | SS | 10 | 153.32 | 52.57 | 14.55 | 155.18 | 55.53 | 14.61 |
| 256 | 2×128 | FF | 5 | 114.51 | 84.90 | 7.66 | 114.45 | 87.65 | 7.47 |
| 256 | 2×128 | FF | 10 | 167.46 | 85.56 | 14.46 | 169.04 | 88.50 | 14.52 |
| 256 | 2×128 | TT | 5 | 115.17 | 86.73 | 7.68 | 116.34 | 89.63 | 7.48 |
| 256 | 2×128 | TT | 10 | 167.14 | 87.19 | 14.48 | 170.29 | 90.34 | 14.54 |
| 256 | 2×128 | SS | 5 | 120.39 | 91.68 | 7.72 | 121.38 | 94.23 | 7.51 |
| 256 | 2×128 | SS | 10 | 174.03 | 92.21 | 14.59 | 176.36 | 95.07 | 14.61 |
| 256 | 4×64 | FF | 5 | 100.64 | 67.38 | 7.66 | 101.46 | 70.58 | 7.46 |
| 256 | 4×64 | FF | 10 | 156.51 | 68.43 | 14.45 | 158.75 | 71.66 | 14.52 |
| 256 | 4×64 | TT | 5 | 101.26 | 67.54 | 7.67 | 101.14 | 70.61 | 7.47 |
| 256 | 4×64 | TT | 10 | 157.49 | 68.60 | 14.48 | 158.95 | 71.74 | 14.53 |
| 256 | 4×64 | SS | 5 | 105.07 | 70.71 | 7.71 | 105.09 | 73.01 | 7.49 |
| 256 | 4×64 | SS | 10 | 163.39 | 71.65 | 14.54 | 164.58 | 74.08 | 14.57 |
| 256 | 8×32 | FF | 5 | 89.58 | 48.28 | 7.66 | 89.98 | 51.80 | 7.47 |
| 256 | 8×32 | FF | 10 | 151.29 | 49.98 | 14.46 | 153.24 | 53.24 | 14.53 |
| 256 | 8×32 | TT | 5 | 90.68 | 49.56 | 7.67 | 91.66 | 53.32 | 7.46 |
| 256 | 8×32 | TT | 10 | 151.90 | 51.22 | 14.46 | 154.55 | 54.79 | 14.52 |
| 256 | 8×32 | SS | 5 | 90.85 | 50.76 | 7.65 | 91.68 | 54.96 | 7.46 |
| 256 | 8×32 | SS | 10 | 152.24 | 52.31 | 14.43 | 154.65 | 56.45 | 14.50 |
| 256 | 16×16 | FF | 5 | 84.77 | 35.17 | 7.71 | 85.68 | 39.85 | 7.52 |
| 256 | 16×16 | FF | 10 | 150.39 | 37.78 | 14.56 | 153.08 | 41.75 | 14.64 |
| 256 | 16×16 | TT | 5 | 84.09 | 35.72 | 7.67 | 85.21 | 40.51 | 7.48 |
| 256 | 16×16 | TT | 10 | 149.03 | 38.43 | 14.49 | 151.77 | 42.51 | 14.55 |
| 256 | 16×16 | SS | 5 | 84.29 | 36.37 | 7.72 | 85.08 | 41.47 | 7.52 |
| 256 | 16×16 | SS | 10 | 148.85 | 38.80 | 14.58 | 150.85 | 43.36 | 14.64 |
| 256 | 32×8 | FF | 5 | 80.51 | 25.49 | 7.67 | 80.41 | 31.96 | 7.47 |
| 256 | 32×8 | FF | 10 | 146.60 | 28.93 | 14.48 | 147.75 | 34.33 | 14.54 |
| 256 | 32×8 | TT | 5 | 80.42 | 25.34 | 7.69 | 80.55 | 31.14 | 7.49 |
| 256 | 32×8 | TT | 10 | 146.70 | 28.79 | 14.50 | 147.95 | 33.42 | 14.58 |
| 256 | 32×8 | SS | 5 | 80.20 | 26.35 | 7.68 | 81.20 | 32.25 | 7.49 |
| 256 | 32×8 | SS | 10 | 145.58 | 29.71 | 14.48 | 148.67 | 34.62 | 14.57 |
| 256 | 64×4 | FF | 5 | 78.55 | 18.79 | 7.69 | 78.03 | 26.53 | 7.49 |
| 256 | 64×4 | FF | 10 | 145.57 | 23.35 | 14.52 | 146.24 | 29.36 | 14.57 |
| 256 | 64×4 | TT | 5 | 78.14 | 18.98 | 7.68 | 79.47 | 26.76 | 7.50 |
| 256 | 64×4 | TT | 10 | 145.40 | 23.53 | 14.51 | 147.92 | 29.56 | 14.59 |
| 256 | 64×4 | SS | 5 | 78.68 | 19.45 | 7.69 | 79.86 | 27.13 | 7.51 |
| 256 | 64×4 | SS | 10 | 146.41 | 24.09 | 14.53 | 148.91 | 29.87 | 14.61 |
| 256 | 128×2 | FF | 5 | 77.52 | 14.59 | 7.67 | 77.70 | 23.46 | 7.49 |
| 256 | 128×2 | FF | 10 | 144.39 | 20.32 | 14.48 | 146.55 | 26.56 | 14.56 |
| 256 | 128×2 | TT | 5 | 76.76 | 14.59 | 7.61 | 77.86 | 23.74 | 7.43 |
| 256 | 128×2 | TT | 10 | 143.88 | 20.27 | 14.36 | 146.36 | 26.76 | 14.44 |
| 256 | 128×2 | SS | 5 | 77.87 | 14.78 | 7.68 | 77.82 | 23.72 | 7.50 |
| 256 | 128×2 | SS | 10 | 145.77 | 20.46 | 14.52 | 146.98 | 26.79 | 14.59 |
| 256 | 256×1 | FF | 5 | 76.99 | 11.85 | 7.64 | 78.56 | 22.06 | 7.47 |
| 256 | 256×1 | FF | 10 | 146.14 | 18.58 | 14.42 | 148.47 | 25.33 | 14.52 |
| 256 | 256×1 | TT | 5 | 77.08 | 11.77 | 7.67 | 77.61 | 22.03 | 7.49 |
| 256 | 256×1 | TT | 10 | 145.27 | 18.30 | 14.51 | 146.88 | 25.39 | 14.57 |
| 256 | 256×1 | SS | 5 | 75.87 | 11.91 | 7.67 | 76.58 | 22.02 | 7.48 |
| 256 | 256×1 | SS | 10 | 142.25 | 18.62 | 14.48 | 144.82 | 25.33 | 14.56 |
