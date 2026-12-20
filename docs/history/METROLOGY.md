# Phase 6 · What the time measurements establish

The extracted output steps average 48.365–127.810 ps. Across all six curves, the 378 adjacent differences are positive. The maximum residual after compensating a 1,800 ps fixture is **+243 ps**. The repeated-probe experiment estimates a different quantity, the difference between two edge times on a shared path.

[Raw six-curve data](../signoff8/chain.json) · [check the physical terms](../../analysis/deskew_terms.py) · [run the experiment](../../analysis/stochastic_cdf.py) · [full precision results](../phase6/cdf.json) · [all 6,912 trial rows](../phase6/trials.csv)

## Absolute error budget

| Corner | Raw rising / falling ps | Nominal half-step ps | Largest half-gap ps | Falling minus rising ps | Midpoint ps |
|---|---:|---:|---:|---:|---:|
| FF | +18 / +72 | ±25 | 29 | 54 | 45 |
| TT | +128 / +194 | ±39 | 50 | 66 | 161 |
| SS | +168 / +243 | ±64 | 73.5 | 75 | 205.5 |

Quantization is bounded by half the local gap for a nearest-code choice within range. The approximate figures use half the mean rising step. They are neither guaranteed bounds across all codes nor noise standard deviations. The observed polarity split includes PMOS/NMOS drive asymmetry, slew, loading and routing. Neither the split nor the pad observation separately identifies transistor contributions.

### Reconciliation using integer-ps SDF arcs

For a removal of k stages, R(k) is the mean rise/fall replica delay from index 63−k to index 63. O(k) is the same interval on the TX path including muxes. Let j be the nearest available reference count to 1,800 ps, used only to partition the error. The actual command k remains unchanged.

1. Quantization Q = 1800 − R(j).
2. Polarity P = ± half the measured falling-minus-rising split, negative for rise.
3. Common path C = R(j) − R(k) + R(k) − O(k). The first difference captures count selection. The second separates into SDF cell and explicit net-delay differences. Cell delays also depend on wire load.

| Corner | k / j | Q ps | P rise / fall ps | Count term ps | Cell term ps | Explicit wire term ps | C ps |
|---|---:|---:|---:|---:|---:|---:|---:|
| FF | 36 / 37 | −11 | −27 / +27 | +50.5 | +10 | −4.5 | +56 |
| TT | 22 / 24 | −17.5 | −33 / +33 | +144 | +36 | −1.5 | +178.5 |
| SS | 13 / 14 | +18 | −37.5 / +37.5 | +124.5 | +64.5 | −1.5 | +187.5 |

Q + P + C reconstructs all six raw observations exactly. The [machine-readable budget](../phase6/budget.json) uses cell and interconnect arcs from the hashed SDF, with per-arc integer rounding. Both replica and TX curves must match the earlier independent extraction. The count discrepancy includes interaction between launch, sampler, reference and routing. One loopback measurement cannot apportion it among these causes or establish one-way TX accuracy. No scalar offset was subtracted from the measurements.

## Paired probit inversion

Each point uses 256 unseen trials, balanced by polarity. N is **per threshold per tap**, so a pair costs 128N binary observations. The random seed is 144159. Independent Gaussian jitter has known standard deviation σ drawn uniformly from 35–60 ps per trial. The simulation draws binomial counts, exactly the sum of N independent threshold responses under this noise model. The estimator has no training set, saved calibration, tap coordinates, corner labels, true thresholds or residual inputs.

For an unknown tap time x and common static error c, probe A succeeds with probability Φ((x+c−tA)/σ). Probe B uses Φ((x+c+E−tB)/σ). For a closing edge, use the complementary outcome. Subtracting inverse CDFs cancels both x and c.

```text
Δ = tB − tA = E + σ [Φ⁻¹(pA) − Φ⁻¹(pB)]
p̂ = (successes + 0.5) / (N + 1)
```

The estimator weights tap contrasts by inverse delta-method variance. When both counts are at the same saturation limit, that tap gets zero weight. No trial was removed. The testbench alone uses the exact extracted times and the signed residual of each corner and edge. The sampled origin ranges from 500 to 1,400 ps.

- **Eye** uses hidden widths of 940–1,060 ps. A known 1,000 ps fixture epoch brings opposite edges into an overlapping probability region. This external timing reference is an assumption. A reference error transfers directly to the width estimate.
- **Skew** compares two modeled target thresholds measured through one shared instrument path. The offsets span ±35, ±55 or ±90 ps in FF, TT or SS. Independent unknown launch offsets on two physical chips would remain confounded.
- **Drift** models a signed slope from −2 to +2 ps/°C and an excursion of 5–30 °C. The instrument path is held fixed. Temperature-dependent instrument drift and correlated supply noise require separate experiments.

| Corner | Quantity | N | MAE ps | RMSE ps | p95 absolute ps | Bias ps |
|---|---|---:|---:|---:|---:|---:|
| FF | eye | 64 | 5.714915 | 7.171117 | 14.546562 | 0.473656 |
| FF | eye | 256 | 2.712362 | 3.369775 | 6.126868 | 0.345017 |
| FF | eye | 1024 | 1.348919 | 1.717440 | 3.388205 | 0.025316 |
| FF | skew | 64 | 4.872037 | 6.120856 | 11.908656 | 0.014686 |
| FF | skew | 256 | 2.412823 | 3.025056 | 5.982811 | 0.005138 |
| FF | skew | 1024 | 1.352526 | 1.696437 | 3.257873 | 0.028905 |
| FF | drift | 64 | 5.003031 | 6.207904 | 11.628973 | 0.577616 |
| FF | drift | 256 | 2.575444 | 3.330995 | 6.898582 | -0.011244 |
| FF | drift | 1024 | 1.260494 | 1.604797 | 3.252887 | -0.056579 |
| TT | eye | 64 | 6.218051 | 7.683609 | 14.013469 | -0.337153 |
| TT | eye | 256 | 3.358854 | 4.205886 | 8.404383 | -0.267041 |
| TT | eye | 1024 | 1.739232 | 2.116705 | 3.912986 | -0.296490 |
| TT | skew | 64 | 6.538064 | 8.209422 | 15.439043 | 0.116435 |
| TT | skew | 256 | 3.071668 | 3.787431 | 7.282066 | 0.429674 |
| TT | skew | 1024 | 1.738452 | 2.207724 | 4.227453 | -0.145500 |
| TT | drift | 64 | 5.882088 | 7.579827 | 15.217319 | 0.201472 |
| TT | drift | 256 | 3.249748 | 4.094163 | 7.987956 | 0.448285 |
| TT | drift | 1024 | 1.531841 | 1.907778 | 3.982632 | -0.068466 |
| SS | eye | 64 | 7.938283 | 9.903956 | 19.555230 | -0.063751 |
| SS | eye | 256 | 3.900620 | 4.987066 | 9.999598 | -0.000384 |
| SS | eye | 1024 | 2.250744 | 2.794389 | 5.709086 | 0.357125 |
| SS | skew | 64 | 8.983640 | 11.174193 | 21.742095 | 1.146317 |
| SS | skew | 256 | 4.516150 | 5.607291 | 10.588806 | 0.087394 |
| SS | skew | 1024 | 2.500968 | 3.135161 | 6.200726 | 0.280334 |
| SS | drift | 64 | 8.185627 | 10.052620 | 18.349093 | -1.087031 |
| SS | drift | 256 | 4.048872 | 5.314425 | 10.700936 | 0.239175 |
| SS | drift | 1024 | 2.103269 | 2.536259 | 4.783715 | 0.149075 |

Only the 1,024-shot condition achieved p95 below 10 ps across all nine comparisons. At 64 shots the worst p95 was 21.742 ps. These results are conditional on the shared path, known noise scale and stable reference. They make no single-shot, absolute, or fabricated-device claim.
