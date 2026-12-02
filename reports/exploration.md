## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 02 Dec 22:13:50 UTC (93,754 of 94,389). Rerun at freeze; numbers here are preliminary.

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 93,749 | 30.3% | 1.70 | 16.5 | -4.99 | -2.58 | -0.54 | 0.00 | 0.52 | 2.53 | 4.92 |
| y30 | 93,724 | 1.4% | 4.48 | 8.0 | -12.25 | -6.99 | -2.35 | 0.00 | 2.31 | 6.44 | 11.49 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 59.7%, θ=0.5 bp: 50.9%, θ=1 bp: 35.3%, θ=1.5 bp: 23.4%, θ=2 bp: 15.3%, θ=3 bp: 7.1%
- y30: θ=0.5 bp: 87.5%, θ=1 bp: 75.8%, θ=2 bp: 55.4%, θ=2.5 bp: 47.0%, θ=3 bp: 39.4%, θ=5 bp: 18.8%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.124 | -0.005 | +0.008 | +0.001 | +0.015 | +0.004 | +0.008 | +0.007 |
| y5 | +0.845 | +0.074 | +0.027 | -0.006 | +0.022 | +0.019 | +0.008 | +0.013 |
| y30 | +0.978 | +0.859 | +0.695 | +0.345 | +0.027 | +0.021 | +0.026 | +0.033 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.563); at k = 0: 0.563.

Within ±500 ms: -500 ms: 0.032, -400 ms: 0.038, -300 ms: 0.058, -200 ms: 0.093, -100 ms: 0.199, +0 ms: 0.563, +100 ms: 0.222, +200 ms: 0.122, +300 ms: 0.075, +400 ms: 0.048, +500 ms: 0.034.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### Event study around boundaries

Ratio = mean in a window / mean in −180…−60 s, per class. Δ = class ratio − plain-minute ratio: minute boundaries sit at the same seconds of the minute, so the within-minute cycle cancels. 95% bootstrap CI resampling whole UTC hours, paired. *No funding* drops events whose window holds a funding settlement (00, 08, 16 UTC). Trades and volume: spot aggTrade on exchange trade time T. |r|: mean |1 s spot mid return| on the `ts_local` grid (about 0.12 s after T).

**H1, last 10 s before the boundary (all boundaries)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 26 | 26 | 1.21 | +0.34 [-0.07, +0.84] | 1.21 | +0.32 [-0.15, +0.90] | +0.072 |
| 15 min | 77 | 26 | 0.75 | -0.12 [-0.30, +0.11] | 0.82 | -0.07 [-0.33, +0.28] | +0.027 |
| 5 min | 208 | 27 | 0.88 | +0.00 [-0.11, +0.12] | 0.75 | -0.13 [-0.32, +0.09] | +0.015 |
| minute | 1240 | 27 | 0.87 | reference | 0.88 | reference | +0.024 |

Rough check, minute vs :30 placebo: Δ trades -0.13 [-0.21, -0.06], Δ volume -0.15 [-0.32, +0.04]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (all boundaries)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.65 | +1.51 [+0.91, +2.25] | 2.49 | +1.36 [+0.71, +2.35] |
| 15 min | 1.72 | +0.58 [+0.21, +1.07] | 1.83 | +0.70 [+0.29, +1.21] |
| 5 min | 1.27 | +0.13 [-0.05, +0.32] | 1.35 | +0.22 [+0.02, +0.44] |
| minute | 1.14 | reference | 1.13 | reference |

**H1, last 10 s before the boundary (no funding)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 23 | 23 | 1.13 | +0.26 [-0.13, +0.77] | 1.03 | +0.15 [-0.29, +0.63] | +0.067 |
| 15 min | 77 | 26 | 0.75 | -0.11 [-0.29, +0.10] | 0.82 | -0.06 [-0.34, +0.29] | +0.027 |
| 5 min | 208 | 27 | 0.88 | +0.01 [-0.09, +0.13] | 0.75 | -0.12 [-0.31, +0.09] | +0.015 |
| minute | 1231 | 27 | 0.86 | reference | 0.87 | reference | +0.021 |

Rough check, minute vs :30 placebo: Δ trades -0.13 [-0.20, -0.06], Δ volume -0.14 [-0.33, +0.05]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (no funding)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 2.60 | +1.46 [+0.84, +2.15] | 2.40 | +1.28 [+0.62, +2.17] |
| 15 min | 1.72 | +0.58 [+0.22, +1.04] | 1.83 | +0.71 [+0.28, +1.25] |
| 5 min | 1.27 | +0.13 [-0.05, +0.34] | 1.35 | +0.23 [+0.04, +0.43] |
| minute | 1.14 | reference | 1.12 | reference |

![Event study, trades](reports/figures/event_study_trades.png)

![Event study, volume](reports/figures/event_study_volume.png)

![Event study, abs_return](reports/figures/event_study_abs_return.png)

