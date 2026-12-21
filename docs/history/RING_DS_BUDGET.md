# Free-running ring and transmit error feedback

> Historical note. Every burst program from `compiler/protocols/bursts.py` is **Fixed Waveform Playback**. For FIFO and input-dependent behavior see the [lane tests](../../PROGRAMMING.md).

10,000 dies per corner, 100 shots per die, seed 457129. One clock is 16666.7 ps. Error units are ps RMS. All simulations use the pinned [IHP-Open-PDK](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib) 96.6 ps slew and 23.4 fF load samples. These are single-cell propagation arcs. Real ring slew, coupling, loading, power, startup and phase noise need extracted simulation.

## Candidate periods and mismatch

Each circuit has odd inversion parity. Rising and falling wavefronts give two transitions per stage over a full period. Added cells are buf_1 and dlygate4sd1_1. The phase decoder must distinguish edge direction. Period p01 and p99 include 2% independent Gaussian stage mismatch shared by rise and fall. Tap range uses nominal arcs.

The last two columns isolate mismatch-induced interval error. Each die measures the same integer tap distance from either a repeated start tap or the taps visited by a free-running ring at 60 MHz. Period gain and nominal polarity asymmetry are removed. Commensurate sampling can repeat the same phase forever. Continuous rotation alone cannot guarantee balanced element usage.

| PVT | Chain | Phases | Period ns | p01 ns | p99 ns | Min tap | Max tap | Frozen | Spinning mean |
|---|---|---|---|---|---|---|---|---|---|
| FF | 11inv | 22 | 2.0144 | 1.9861 | 2.0421 | 89.3198 | 93.8057 | 2.5180 | 0.1848 |
| FF | 7inv+buf | 16 | 1.4849 | 1.4610 | 1.5091 | 89.3198 | 103.4560 | 2.2020 | 0.1543 |
| FF | 7inv+dly | 16 | 1.5874 | 1.5600 | 1.6134 | 89.3198 | 158.9950 | 2.3855 | 0.3856 |
| TT | 11inv | 22 | 2.6975 | 2.6594 | 2.7360 | 117.8500 | 127.3790 | 3.3900 | 0.2048 |
| TT | 7inv+buf | 16 | 2.0080 | 1.9755 | 2.0406 | 117.8500 | 149.2280 | 2.9514 | 0.2044 |
| TT | 7inv+dly | 16 | 2.1620 | 2.1260 | 2.1986 | 117.8500 | 229.2750 | 3.2702 | 0.3856 |
| SS | 11inv | 22 | 3.6786 | 3.6286 | 3.7310 | 162.2220 | 172.1950 | 4.6128 | 0.7967 |
| SS | 7inv+buf | 16 | 2.7669 | 2.7227 | 2.8134 | 162.2220 | 217.9060 | 4.0935 | 0.6838 |
| SS | 7inv+dly | 16 | 3.0115 | 2.9610 | 3.0638 | 162.2220 | 343.8480 | 4.5286 | 0.9280 |

## Receive timing

The baseline and quadrature cases reuse the previous rising-edge model with ideal trim. Matched retains 15% of the supply disturbance. The 11-inverter ring uses a calibrated per-die phase table, ideal wrap counter and two time samples. Each die holds one target interval uniform across one clock. All receive modes share the same 20 ps RMS reference jitter and Gaussian rail sequence with 1.5% delay shift per 10 mV. Independent thermal jitter is 0.15 ps per stage. The rail is constant over one clock and independent across clocks. Edge ordering near a reference boundary uses the same local scale. No counter slip, bubble or metastability penalty is included.

ring-counter uses nominal calibrated duration for all wraps. ring-lag estimates speed from the previous pair of sampled clock edges. ring-two-refs uses both edges bracketing the event, so its estimate arrives after the next reference. It assumes exact clock spacing apart from the modeled input jitter. ring-wrap-oracle assumes an independent perfect time anchor at the latest ring wrap. A digital wrap count alone cannot provide that anchor. The precision column is pooled within-die standard deviation divided by sqrt(shots). The mean column includes bias.

| PVT | mV | Mode | Single | Mean | Precision |
|---|---|---|---|---|---|
| FF | 5 | 32x8 | 80.5275 | 25.5029 | 7.6767 |
| FF | 5 | quad | 35.1132 | 12.8240 | 3.2852 |
| FF | 5 | matched | 30.4238 | 12.8782 | 2.7703 |
| FF | 5 | ring-counter | 83.8137 | 8.4921 | 8.3802 |
| FF | 5 | ring-lag | 115.3925 | 4.3622 | 11.5891 |
| FF | 5 | ring-two-refs | 39.6115 | 4.2389 | 3.9582 |
| FF | 5 | ring-wrap-oracle | 34.3657 | 7.8835 | 3.3618 |
| FF | 10 | 32x8 | 147.1342 | 29.0284 | 14.4969 |
| FF | 10 | quad | 46.6904 | 13.1907 | 4.5014 |
| FF | 10 | matched | 30.7474 | 12.8571 | 2.8071 |
| FF | 10 | ring-counter | 150.4954 | 15.1967 | 15.0480 |
| FF | 10 | ring-lag | 210.5004 | 5.0311 | 21.1500 |
| FF | 10 | ring-two-refs | 39.6311 | 4.2557 | 3.9600 |
| FF | 10 | ring-wrap-oracle | 37.5257 | 6.7834 | 3.7093 |
| TT | 5 | 32x8 | 80.6898 | 25.7995 | 7.6839 |
| TT | 5 | quad | 35.3696 | 13.7587 | 3.2748 |
| TT | 5 | matched | 30.7396 | 13.8397 | 2.7586 |
| TT | 5 | ring-counter | 90.2821 | 9.1611 | 9.0269 |
| TT | 5 | ring-lag | 124.2371 | 5.5655 | 12.4738 |
| TT | 5 | ring-two-refs | 49.9677 | 5.4591 | 4.9919 |
| TT | 5 | ring-wrap-oracle | 42.3439 | 14.8438 | 3.9857 |
| TT | 10 | 32x8 | 147.3332 | 29.3777 | 14.5102 |
| TT | 10 | quad | 46.6480 | 14.1184 | 4.4684 |
| TT | 10 | matched | 31.0859 | 13.8353 | 2.7978 |
| TT | 10 | ring-counter | 154.4326 | 15.6201 | 15.4415 |
| TT | 10 | ring-lag | 216.0514 | 6.1165 | 21.7053 |
| TT | 10 | ring-two-refs | 49.9329 | 5.4392 | 4.9886 |
| TT | 10 | ring-wrap-oracle | 46.9377 | 12.0472 | 4.5594 |
| SS | 5 | 32x8 | 80.8128 | 26.7970 | 7.6625 |
| SS | 5 | quad | 35.8156 | 14.8849 | 3.2740 |
| SS | 5 | matched | 31.2665 | 15.0074 | 2.7568 |
| SS | 5 | ring-counter | 101.3160 | 10.1229 | 10.1317 |
| SS | 5 | ring-lag | 138.6807 | 7.2229 | 13.9190 |
| SS | 5 | ring-two-refs | 65.5250 | 7.1206 | 6.5465 |
| SS | 5 | ring-wrap-oracle | 54.3930 | 25.4014 | 4.8340 |
| SS | 10 | 32x8 | 146.9819 | 30.3152 | 14.4546 |
| SS | 10 | quad | 46.9462 | 15.0464 | 4.4694 |
| SS | 10 | matched | 31.5997 | 14.9757 | 2.7966 |
| SS | 10 | ring-counter | 160.7778 | 16.2114 | 16.0764 |
| SS | 10 | ring-lag | 224.1292 | 7.6533 | 22.5127 |
| SS | 10 | ring-two-refs | 65.5476 | 7.1041 | 6.5490 |
| SS | 10 | ring-wrap-oracle | 61.0312 | 20.1153 | 5.7911 |

The precision column assumes independent shots and can be misleading for correlated sequences, especially ring-lag. Use the measured mean RMS to compare bursts.

### Supply-only sensitivity

First-order RMS is span × fractional sensitivity / sqrt(3) for uniform phase, excluding quantization, thermal and reference error. A common frequency shift across all wraps integrates for the whole signal interval. The final column needs an independent wrap time anchor. Its low error cannot be credited to a free counter.

| PVT | mV | Full clock or ring counter | Quad | Matched | Ideal last wrap |
|---|---|---|---|---|---|
| FF | 5 | 72.1689 | 18.0422 | 2.7063 | 8.7225 |
| FF | 10 | 144.3379 | 36.0845 | 5.4127 | 17.4450 |
| TT | 5 | 72.1689 | 18.0422 | 2.7063 | 11.6806 |
| TT | 10 | 144.3379 | 36.0845 | 5.4127 | 23.3612 |
| SS | 5 | 72.1689 | 18.0422 | 2.7063 | 15.9287 |
| SS | 10 | 144.3379 | 36.0845 | 5.4127 | 31.8575 |

## Transmit timing

Commanded absolute edges are separated by 256.37 nominal 65.1043 ps ticks, starting at a random offset. Nearest uses the closer physical transition. DS accumulates the local fraction with a 12-bit integer residue initialized at half scale. For equal steps the carry error is the first difference of bounded residue, up to fractional rounding. Unequal physical steps weight this error differently. A constant fractional request can produce periodic tones. Interval RMS measures edge-to-edge period error. The low band includes DC and FFT bins up to 0.05 cycles/edge over the 100 samples.

65ps is an ideal separate uniform tap grid. Native uses the 11-inverter ring's actual calibrated nonuniform edges. Both isolate quantization. Noisy adds jitter, thermal noise and a supply delay proportional to time since the nominal reference boundary, with ideal per-clock re-anchoring and sufficient scheduling lead. This is a sensitivity model, not a demonstrated feedback loop. Noisy transmit deadlines may use different instantaneous reference phases from the receiver. No protocol error rate is inferred from RMS alone.

| PVT | mV | Mode | Edge | Mean | Interval | Low band |
|---|---|---|---|---|---|---|
| FF | 5 | 65ps-nearest | 18.7940 | 0.1871 | 31.4317 | 2.2341 |
| FF | 5 | native-nearest | 26.4570 | 2.6191 | 37.2951 | 8.7890 |
| FF | 5 | noisy-nearest | 79.3079 | 7.9947 | 112.0007 | 26.2686 |
| FF | 5 | 65ps-DS | 26.5101 | 0.1871 | 46.0507 | 1.3792 |
| FF | 5 | native-DS | 37.3142 | 0.2893 | 64.7214 | 1.9807 |
| FF | 5 | noisy-DS | 83.5805 | 7.5471 | 123.8807 | 24.8435 |
| FF | 10 | 65ps-nearest | 18.7940 | 0.1871 | 31.4317 | 2.2341 |
| FF | 10 | native-nearest | 26.4570 | 2.6191 | 37.2951 | 8.7890 |
| FF | 10 | noisy-nearest | 147.8342 | 14.9177 | 208.7889 | 48.9863 |
| FF | 10 | 65ps-DS | 26.5101 | 0.1871 | 46.0507 | 1.3792 |
| FF | 10 | native-DS | 37.3142 | 0.2893 | 64.7214 | 1.9807 |
| FF | 10 | noisy-DS | 150.1796 | 14.6753 | 215.3992 | 48.2422 |
| TT | 5 | 65ps-nearest | 18.7940 | 0.1886 | 31.4323 | 2.2343 |
| TT | 5 | native-nearest | 35.5092 | 3.5704 | 50.1429 | 11.8293 |
| TT | 5 | noisy-nearest | 82.9238 | 8.2122 | 117.2436 | 27.5459 |
| TT | 5 | 65ps-DS | 26.5006 | 0.1886 | 46.0091 | 1.3883 |
| TT | 5 | native-DS | 50.0774 | 0.4222 | 86.8723 | 2.7048 |
| TT | 5 | noisy-DS | 90.0905 | 7.4205 | 136.9319 | 25.0351 |
| TT | 10 | 65ps-nearest | 18.7940 | 0.1886 | 31.4323 | 2.2343 |
| TT | 10 | native-nearest | 35.5092 | 3.5704 | 50.1429 | 11.8293 |
| TT | 10 | noisy-nearest | 150.0655 | 14.8515 | 212.1543 | 49.8479 |
| TT | 10 | 65ps-DS | 26.5006 | 0.1886 | 46.0091 | 1.3883 |
| TT | 10 | native-DS | 50.0774 | 0.4222 | 86.8723 | 2.7048 |
| TT | 10 | noisy-DS | 154.1165 | 14.4330 | 223.5647 | 48.5143 |
| SS | 5 | 65ps-nearest | 18.7940 | 0.1864 | 31.4322 | 2.2341 |
| SS | 5 | native-nearest | 48.4054 | 5.1556 | 68.3861 | 16.2651 |
| SS | 5 | noisy-nearest | 89.2677 | 9.0376 | 126.2627 | 29.6394 |
| SS | 5 | 65ps-DS | 26.4904 | 0.1864 | 46.0046 | 1.3762 |
| SS | 5 | native-DS | 68.2719 | 0.5341 | 118.4656 | 3.6282 |
| SS | 5 | noisy-DS | 101.3743 | 7.5017 | 158.9104 | 25.1141 |
| SS | 10 | 65ps-nearest | 18.7940 | 0.1864 | 31.4322 | 2.2341 |
| SS | 10 | native-nearest | 48.4054 | 5.1556 | 68.3861 | 16.2651 |
| SS | 10 | noisy-nearest | 153.7891 | 15.4094 | 217.5388 | 50.9691 |
| SS | 10 | 65ps-DS | 26.4904 | 0.1864 | 46.0046 | 1.3762 |
| SS | 10 | native-DS | 68.2719 | 0.5341 | 118.4656 | 3.6282 |
| SS | 10 | noisy-DS | 161.0830 | 14.5827 | 237.8591 | 48.5194 |

### Repeated fractional offset

The same random fractional offset repeats for each die on an ideal uniform 65.1043 ps grid with no rail or clock noise. Nearest creates a fixed bias. Error feedback trades that bias for alternating interval errors. The bound for the mean is half a tap divided by the shot count plus half a 12-bit fractional step. It applies only to uniform taps.

| Mode | Edge | Mean | Interval | Low band |
|---|---|---|---|---|
| nearest | 18.7908 | 18.7908 | 0.0000 | 18.7908 |
| DS | 26.5586 | 0.1874 | 46.1266 | 1.3536 |
