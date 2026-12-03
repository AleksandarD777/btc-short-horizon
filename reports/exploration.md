## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 02 Dec 22:21:22 UTC (94,206 of 94,841). Rerun at freeze; numbers here are preliminary.

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 94,201 | 30.4% | 1.70 | 16.5 | -4.98 | -2.58 | -0.53 | 0.00 | 0.51 | 2.53 | 4.91 |
| y30 | 94,176 | 1.4% | 4.47 | 8.0 | -12.23 | -6.98 | -2.34 | 0.00 | 2.29 | 6.43 | 11.45 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 59.6%, θ=0.5 bp: 50.8%, θ=1 bp: 35.2%, θ=1.5 bp: 23.4%, θ=2 bp: 15.2%, θ=3 bp: 7.0%
- y30: θ=0.5 bp: 87.5%, θ=1 bp: 75.7%, θ=2 bp: 55.3%, θ=2.5 bp: 46.9%, θ=3 bp: 39.3%, θ=5 bp: 18.7%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.124 | -0.005 | +0.008 | +0.001 | +0.015 | +0.004 | +0.008 | +0.007 |
| y5 | +0.845 | +0.074 | +0.027 | -0.006 | +0.022 | +0.019 | +0.008 | +0.013 |
| y30 | +0.978 | +0.859 | +0.695 | +0.345 | +0.027 | +0.021 | +0.026 | +0.032 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.563); at k = 0: 0.563.

Within ±500 ms: -500 ms: 0.032, -400 ms: 0.037, -300 ms: 0.058, -200 ms: 0.093, -100 ms: 0.199, +0 ms: 0.563, +100 ms: 0.222, +200 ms: 0.122, +300 ms: 0.075, +400 ms: 0.048, +500 ms: 0.034.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### Event study around boundaries

Ratio = mean in a window / mean in −180…−60 s, per class. Δ = class ratio − plain-minute ratio: minute boundaries sit at the same seconds of the minute, so the within-minute cycle cancels. 95% bootstrap CI resampling whole UTC hours, paired. *No funding* drops events whose window holds a funding settlement (00, 08, 16 UTC). Trades and volume: spot aggTrade on exchange trade time T. |r|: mean |1 s spot mid return| on the `ts_local` grid (about 0.12 s after T).

**H1, last 10 s before the boundary (all boundaries)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 26 | 26 | 1.21 | +0.34 [-0.07, +0.84] | 1.21 | +0.32 [-0.15, +0.91] | +0.072 |
| 15 min | 78 | 27 | 0.73 | -0.14 [-0.32, +0.08] | 0.78 | -0.10 [-0.36, +0.24] | +0.027 |
| 5 min | 209 | 27 | 0.87 | -0.00 [-0.12, +0.11] | 0.74 | -0.14 [-0.33, +0.08] | +0.015 |
| minute | 1246 | 27 | 0.87 | reference | 0.88 | reference | +0.023 |

Rough check, minute vs :30 placebo: Δ trades -0.13 [-0.21, -0.06], Δ volume -0.15 [-0.33, +0.03]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (all boundaries)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.65 | +1.51 [+0.91, +2.25] | 2.49 | +1.36 [+0.71, +2.35] |
| 15 min | 1.68 | +0.54 [+0.18, +1.02] | 1.81 | +0.68 [+0.26, +1.19] |
| 5 min | 1.26 | +0.12 [-0.06, +0.30] | 1.35 | +0.22 [+0.02, +0.44] |
| minute | 1.14 | reference | 1.13 | reference |

**H1, last 10 s before the boundary (no funding)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 23 | 23 | 1.13 | +0.26 [-0.13, +0.77] | 1.03 | +0.16 [-0.29, +0.64] | +0.067 |
| 15 min | 78 | 27 | 0.73 | -0.13 [-0.32, +0.08] | 0.78 | -0.09 [-0.37, +0.26] | +0.027 |
| 5 min | 209 | 27 | 0.87 | +0.01 [-0.09, +0.12] | 0.74 | -0.13 [-0.31, +0.07] | +0.015 |
| minute | 1237 | 27 | 0.86 | reference | 0.87 | reference | +0.021 |

Rough check, minute vs :30 placebo: Δ trades -0.13 [-0.20, -0.06], Δ volume -0.15 [-0.33, +0.04]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (no funding)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.60 | +1.46 [+0.84, +2.16] | 2.40 | +1.28 [+0.63, +2.17] |
| 15 min | 1.68 | +0.54 [+0.19, +0.98] | 1.81 | +0.69 [+0.27, +1.21] |
| 5 min | 1.26 | +0.12 [-0.06, +0.32] | 1.35 | +0.23 [+0.03, +0.43] |
| minute | 1.14 | reference | 1.12 | reference |

![Event study, trades](reports/figures/event_study_trades.png)

![Event study, volume](reports/figures/event_study_volume.png)

![Event study, abs_return](reports/figures/event_study_abs_return.png)

### Mean y5 by feature decile

94,201 grid points (the baseline's rows) over 27 hours, pre-cutoff and in-sample: the deciles use all rows at once, so this describes the data, it does not test a forecast. Equal-count bins by rank; where a feature is often exactly 0, ties are split by time order, so neighbouring deciles can hold the same value. 95% bands and the spread CI resample whole UTC hours.

| feature | exact 0 | decile 1 (bp) | decile 10 (bp) | 10 − 1 (bp) [95% CI] | what the shape shows |
|---|---|---|---|---|---|
| spot_imbalance | 0% | -0.791 | +0.690 | +1.481 [+1.385, +1.567] | Steepest feature; rises steadily across all deciles |
| perp_imbalance | 0% | -0.617 | +0.596 | +1.214 [+1.143, +1.284] | Almost a straight line; a bit flatter than spot |
| spot_ofi_1s | 0% | -0.577 | +0.485 | +1.062 [+0.989, +1.120] | Rising; steepest in the outer deciles, flat in 4–8 |
| spot_ofi_5s | 0% | -0.388 | +0.291 | +0.679 [+0.557, +0.793] | Rising but levels off from decile 7; half the 1 s spread |
| perp_ofi_1s | 0% | -0.536 | +0.469 | +1.005 [+0.945, +1.063] | Like spot OFI 1 s: flat middle, steep tails |
| perp_ofi_5s | 0% | -0.399 | +0.292 | +0.691 [+0.603, +0.790] | Rising, flattening at the top; weaker than 1 s |
| spot_trade_imb_1s | 21% | -0.408 | +0.302 | +0.710 [+0.656, +0.764] | Flat around 0 in deciles 4–7 (21% exact 0), signal in tails |
| spot_trade_imb_5s | 0% | -0.199 | +0.159 | +0.358 [+0.226, +0.495] | Weakest flow feature; shallow rise, wide bands |
| perp_trade_imb_1s | 3% | -0.425 | +0.375 | +0.800 [+0.726, +0.876] | Rising, tails steeper; a bit stronger than spot |
| perp_trade_imb_5s | 0% | -0.292 | +0.204 | +0.496 [+0.392, +0.604] | Shallow steady rise; weaker than 1 s |
| spot_ret_1s | 71% | -0.492 | +0.393 | +0.884 [+0.796, +0.965] | Only the tails move (71% exact 0): same-direction on its own |
| spot_ret_1_5s | 37% | -0.191 | +0.096 | +0.287 [+0.159, +0.437] | Weak, shallow rise; decile 10 dips below 9 (bands overlap) |
| perp_ret_1s | 65% | -0.521 | +0.441 | +0.961 [+0.901, +1.013] | Like spot 1 s return: flat middle, same-direction tails |
| basis_bp | 0% | -0.248 | +0.288 | +0.536 [+0.393, +0.743] | Flat in deciles 3–9; only the extremes lean toward closing the gap |

![Mean y5 by feature decile](reports/figures/feature_deciles.png)

