## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 02 Dec 20:03:24 UTC (85,928 of 86,563). Rerun at freeze; numbers here are preliminary.

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 85,923 | 30.1% | 1.70 | 16.7 | -4.99 | -2.60 | -0.53 | 0.00 | 0.52 | 2.54 | 4.94 |
| y30 | 85,898 | 1.4% | 4.48 | 8.1 | -11.91 | -7.03 | -2.34 | 0.01 | 2.31 | 6.45 | 11.70 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 59.8%, θ=0.5 bp: 51.0%, θ=1 bp: 35.5%, θ=1.5 bp: 23.6%, θ=2 bp: 15.4%, θ=3 bp: 7.1%
- y30: θ=0.5 bp: 87.4%, θ=1 bp: 75.7%, θ=2 bp: 55.3%, θ=2.5 bp: 47.0%, θ=3 bp: 39.5%, θ=5 bp: 18.9%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.124 | -0.001 | +0.006 | +0.003 | +0.018 | +0.004 | +0.008 | +0.007 |
| y5 | +0.845 | +0.075 | +0.026 | -0.005 | +0.027 | +0.023 | +0.009 | +0.013 |
| y30 | +0.978 | +0.860 | +0.695 | +0.348 | +0.031 | +0.026 | +0.028 | +0.033 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.561); at k = 0: 0.561.

Within ±500 ms: -500 ms: 0.033, -400 ms: 0.038, -300 ms: 0.060, -200 ms: 0.095, -100 ms: 0.201, +0 ms: 0.561, +100 ms: 0.224, +200 ms: 0.121, +300 ms: 0.078, +400 ms: 0.049, +500 ms: 0.035.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### H1: activity in the last 10 s before a boundary

Spot aggTrade on exchange trade time T. Ratio = mean in −10…0 s / mean in −180…−60 s; Δ = ratio − placebo ratio, 95% bootstrap CI (boundaries resampled). Signed flow: mean taker buy − sell in −10…0 s.

| class | n | trades ratio | Δ trades [95% CI] | volume ratio | Δ volume [95% CI] | signed flow (BTC/s) |
|---|---|---|---|---|---|---|
| hourly | 24 | 1.04 | +0.06 [-0.29, +0.57] | 1.06 | +0.07 [-0.34, +0.59] | +0.061 |
| 15 min | 71 | 0.77 | -0.22 [-0.40, -0.00] | 0.81 | -0.18 [-0.47, +0.15] | +0.025 |
| 5 min | 190 | 0.87 | -0.11 [-0.25, +0.01] | 0.75 | -0.24 [-0.47, -0.03] | +0.014 |
| minute | 1136 | 0.89 | -0.10 [-0.18, -0.01] | 0.90 | -0.09 [-0.28, +0.08] | +0.023 |
| placebo :30 | 1420 | 0.99 | +0.00 [-0.08, +0.08] | 0.99 | +0.00 [-0.20, +0.18] | +0.019 |
| hourly, no funding | 21 | 0.92 | -0.06 [-0.40, +0.39] | 0.84 | -0.15 [-0.53, +0.27] | +0.055 |

![Event study, trades](reports/figures/event_study.png)

![Event study, volume](reports/figures/event_study_volume.png)

