## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 02 Dec 20:11:39 UTC (86,423 of 87,058). Rerun at freeze; numbers here are preliminary.

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 86,418 | 30.1% | 1.70 | 16.8 | -4.99 | -2.59 | -0.53 | 0.00 | 0.52 | 2.53 | 4.92 |
| y30 | 86,393 | 1.4% | 4.47 | 8.1 | -11.89 | -7.02 | -2.34 | 0.01 | 2.30 | 6.43 | 11.69 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 59.7%, θ=0.5 bp: 50.9%, θ=1 bp: 35.4%, θ=1.5 bp: 23.5%, θ=2 bp: 15.3%, θ=3 bp: 7.1%
- y30: θ=0.5 bp: 87.4%, θ=1 bp: 75.6%, θ=2 bp: 55.2%, θ=2.5 bp: 46.9%, θ=3 bp: 39.4%, θ=5 bp: 18.8%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.124 | -0.001 | +0.007 | +0.003 | +0.017 | +0.004 | +0.008 | +0.007 |
| y5 | +0.845 | +0.075 | +0.026 | -0.005 | +0.027 | +0.023 | +0.009 | +0.013 |
| y30 | +0.978 | +0.860 | +0.695 | +0.348 | +0.031 | +0.025 | +0.028 | +0.034 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.561); at k = 0: 0.561.

Within ±500 ms: -500 ms: 0.033, -400 ms: 0.038, -300 ms: 0.059, -200 ms: 0.094, -100 ms: 0.201, +0 ms: 0.561, +100 ms: 0.224, +200 ms: 0.121, +300 ms: 0.078, +400 ms: 0.049, +500 ms: 0.035.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### H1: activity in the last 10 s before a boundary

Spot aggTrade on exchange trade time T. Ratio = mean in −10…0 s / mean in −180…−60 s; Δ = ratio − placebo ratio (same funding set), 95% bootstrap CI resampling whole UTC hours, paired with the placebo. *No funding* drops events whose window holds a funding settlement (00, 08, 16 UTC). Signed flow: mean taker buy − sell in −10…0 s.

**All boundaries**

| class | events | hours | trades ratio | Δ trades [95% CI] | volume ratio | Δ volume [95% CI] | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 24 | 24 | 1.04 | +0.06 [-0.28, +0.56] | 1.06 | +0.07 [-0.37, +0.66] | +0.061 |
| 15 min | 71 | 24 | 0.77 | -0.22 [-0.39, -0.00] | 0.81 | -0.18 [-0.43, +0.16] | +0.025 |
| 5 min | 192 | 25 | 0.87 | -0.11 [-0.22, -0.00] | 0.75 | -0.24 [-0.41, -0.05] | +0.014 |
| minute | 1142 | 25 | 0.89 | -0.10 [-0.16, -0.04] | 0.90 | -0.09 [-0.25, +0.08] | +0.023 |
| placebo :30 | 1429 | 25 | 0.98 | +0.00 [+0.00, +0.00] | 0.99 | +0.00 [+0.00, +0.00] | +0.019 |

**No funding**

| class | events | hours | trades ratio | Δ trades [95% CI] | volume ratio | Δ volume [95% CI] | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 21 | 21 | 0.92 | -0.05 [-0.38, +0.40] | 0.84 | -0.13 [-0.49, +0.27] | +0.055 |
| 15 min | 71 | 24 | 0.77 | -0.21 [-0.38, +0.00] | 0.81 | -0.16 [-0.42, +0.17] | +0.025 |
| 5 min | 192 | 25 | 0.87 | -0.10 [-0.19, -0.00] | 0.75 | -0.23 [-0.39, -0.04] | +0.014 |
| minute | 1133 | 25 | 0.88 | -0.10 [-0.16, -0.05] | 0.89 | -0.08 [-0.24, +0.09] | +0.021 |
| placebo :30 | 1417 | 25 | 0.97 | +0.00 [+0.00, +0.00] | 0.97 | +0.00 [+0.00, +0.00] | +0.018 |


![Event study, trades](reports/figures/event_study.png)

![Event study, volume](reports/figures/event_study_volume.png)

