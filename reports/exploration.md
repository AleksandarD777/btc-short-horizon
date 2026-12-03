## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 02 Dec 22:21:22 UTC (93,145 of 94,841). Rerun at freeze; numbers here are preliminary.

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 93,140 | 30.6% | 1.62 | 9.6 | -4.84 | -2.54 | -0.52 | 0.00 | 0.51 | 2.49 | 4.75 |
| y30 | 93,115 | 1.4% | 4.24 | 3.8 | -11.74 | -6.82 | -2.33 | 0.01 | 2.29 | 6.34 | 10.97 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 59.4%, θ=0.5 bp: 50.6%, θ=1 bp: 35.0%, θ=1.5 bp: 23.1%, θ=2 bp: 14.9%, θ=3 bp: 6.8%
- y30: θ=0.5 bp: 87.4%, θ=1 bp: 75.5%, θ=2 bp: 55.0%, θ=2.5 bp: 46.6%, θ=3 bp: 39.0%, θ=5 bp: 18.3%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.129 | -0.006 | +0.012 | -0.002 | +0.008 | -0.004 | +0.006 | +0.002 |
| y5 | +0.846 | +0.066 | +0.025 | -0.010 | +0.009 | +0.009 | +0.000 | +0.002 |
| y30 | +0.978 | +0.854 | +0.686 | +0.328 | -0.001 | -0.007 | -0.005 | +0.006 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.583); at k = 0: 0.583.

Within ±500 ms: -500 ms: 0.030, -400 ms: 0.035, -300 ms: 0.052, -200 ms: 0.090, -100 ms: 0.207, +0 ms: 0.583, +100 ms: 0.232, +200 ms: 0.130, +300 ms: 0.081, +400 ms: 0.054, +500 ms: 0.039.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### Event study around boundaries

Ratio = mean in a window / mean in −180…−60 s, per class. Δ = class ratio − plain-minute ratio: minute boundaries sit at the same seconds of the minute, so the within-minute cycle cancels. 95% bootstrap CI resampling whole UTC hours, paired. *No funding* drops events whose window holds a funding settlement (00, 08, 16 UTC). Trades and volume: spot aggTrade on exchange trade time T. |r|: mean |1 s spot mid return| on the `ts_local` grid (about 0.12 s after T).

**H1, last 10 s before the boundary (all boundaries)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 24 | 24 | 1.17 | +0.30 [-0.09, +0.77] | 1.18 | +0.30 [-0.09, +0.77] | +0.073 |
| 15 min | 76 | 27 | 0.74 | -0.14 [-0.31, +0.08] | 0.79 | -0.09 [-0.36, +0.26] | +0.026 |
| 5 min | 202 | 27 | 0.89 | +0.02 [-0.08, +0.13] | 0.77 | -0.11 [-0.30, +0.13] | +0.016 |
| minute | 1202 | 27 | 0.87 | reference | 0.88 | reference | +0.021 |

Rough check, minute vs :30 placebo: Δ trades -0.11 [-0.17, -0.06], Δ volume -0.12 [-0.26, +0.03]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (all boundaries)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.49 | +1.37 [+0.83, +2.08] | 2.36 | +1.25 [+0.63, +2.15] |
| 15 min | 1.61 | +0.49 [+0.12, +0.98] | 1.74 | +0.63 [+0.21, +1.15] |
| 5 min | 1.26 | +0.15 [-0.03, +0.33] | 1.37 | +0.27 [+0.07, +0.47] |
| minute | 1.12 | reference | 1.11 | reference |

**H1, last 10 s before the boundary (no funding)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 22 | 22 | 1.18 | +0.31 [-0.09, +0.82] | 1.13 | +0.25 [-0.18, +0.70] | +0.070 |
| 15 min | 76 | 27 | 0.74 | -0.14 [-0.32, +0.07] | 0.79 | -0.09 [-0.37, +0.27] | +0.026 |
| 5 min | 202 | 27 | 0.89 | +0.02 [-0.08, +0.14] | 0.77 | -0.10 [-0.31, +0.12] | +0.016 |
| minute | 1196 | 27 | 0.87 | reference | 0.88 | reference | +0.021 |

Rough check, minute vs :30 placebo: Δ trades -0.11 [-0.17, -0.05], Δ volume -0.12 [-0.26, +0.04]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (no funding)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.60 | +1.49 [+0.85, +2.21] | 2.43 | +1.33 [+0.64, +2.28] |
| 15 min | 1.61 | +0.49 [+0.16, +0.98] | 1.74 | +0.63 [+0.23, +1.21] |
| 5 min | 1.26 | +0.15 [-0.03, +0.32] | 1.37 | +0.26 [+0.08, +0.46] |
| minute | 1.12 | reference | 1.11 | reference |

![Event study, trades](reports/figures/event_study_trades.png)

![Event study, volume](reports/figures/event_study_volume.png)

![Event study, abs_return](reports/figures/event_study_abs_return.png)

### Mean y5 by feature decile

93,140 grid points (the baseline's rows) over 27 hours, pre-cutoff and in-sample: the deciles use all rows at once, so this describes the data, it does not test a forecast. Equal-count bins by rank; where a feature is often exactly 0, ties are split by time order, so neighbouring deciles can hold the same value. 95% bands and the spread CI resample whole UTC hours.

| feature | exact 0 | decile 1 (bp) | decile 10 (bp) | 10 − 1 (bp) [95% CI] | what the shape shows |
|---|---|---|---|---|---|
| spot_imbalance | 0% | -0.779 | +0.682 | +1.462 [+1.374, +1.540] | Steepest feature; rises steadily across all deciles |
| perp_imbalance | 0% | -0.621 | +0.599 | +1.220 [+1.151, +1.290] | Almost a straight line; a bit flatter than spot |
| spot_ofi_1s | 0% | -0.574 | +0.483 | +1.058 [+0.976, +1.121] | Rising; steepest in the outer deciles, flat in 4–8 |
| spot_ofi_5s | 0% | -0.372 | +0.273 | +0.645 [+0.507, +0.779] | Rising but levels off from decile 7; half the 1 s spread |
| perp_ofi_1s | 0% | -0.531 | +0.464 | +0.994 [+0.935, +1.063] | Like spot OFI 1 s: flat middle, steep tails |
| perp_ofi_5s | 0% | -0.377 | +0.270 | +0.647 [+0.540, +0.749] | Rising, flattening at the top; weaker than 1 s |
| spot_trade_imb_1s | 21% | -0.413 | +0.285 | +0.698 [+0.624, +0.759] | Flat around 0 in deciles 4–7 (21% exact 0), signal in tails |
| spot_trade_imb_5s | 0% | -0.176 | +0.126 | +0.302 [+0.179, +0.427] | Weakest flow feature; shallow rise, wide bands |
| perp_trade_imb_1s | 3% | -0.410 | +0.350 | +0.760 [+0.700, +0.823] | Rising, tails steeper; a bit stronger than spot |
| perp_trade_imb_5s | 0% | -0.268 | +0.180 | +0.448 [+0.340, +0.554] | Shallow steady rise; weaker than 1 s |
| spot_ret_1s | 71% | -0.501 | +0.396 | +0.897 [+0.823, +0.975] | Only the tails move (71% exact 0): same-direction on its own |
| spot_ret_1_5s | 37% | -0.181 | +0.073 | +0.254 [+0.104, +0.425] | Weak, shallow rise; decile 10 dips below 9 (bands overlap) |
| perp_ret_1s | 65% | -0.531 | +0.443 | +0.974 [+0.919, +1.028] | Like spot 1 s return: flat middle, same-direction tails |
| basis_bp | 0% | -0.255 | +0.289 | +0.544 [+0.398, +0.739] | Flat in deciles 3–9; only the extremes lean toward closing the gap |

![Mean y5 by feature decile](reports/figures/feature_deciles.png)

