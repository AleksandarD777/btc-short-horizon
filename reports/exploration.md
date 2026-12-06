## Exploration (pre-cutoff data)

Kept grid points from 01 Dec 20:00:42 UTC to 05 Dec 10:24:07 UTC (294,604 of 311,006).

### The market

Spot mid between 42,002 and 60,751 USD; hourly realised volatility of the 1 s return between 26 and 343 bp per hour (kept seconds, scaled to a full hour).

![Market overview](reports/figures/market_overview.png)

### Targets

| | n | exact zeros | std (bp) | excess kurtosis | q1 | q5 | q25 | q50 | q75 | q95 | q99 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| y5 | 294,599 | 12.6% | 4.78 | 8.9 | -14.26 | -7.49 | -1.69 | 0.00 | 1.59 | 7.17 | 14.25 |
| y30 | 294,574 | 0.6% | 11.38 | 6.7 | -33.01 | -18.39 | -4.97 | -0.16 | 4.13 | 17.15 | 34.03 |

Share of kept points with |y| > θ:

- y5: θ=0.25 bp: 80.6%, θ=0.5 bp: 74.3%, θ=1 bp: 62.6%, θ=1.5 bp: 52.5%, θ=2 bp: 44.4%, θ=3 bp: 32.7%
- y30: θ=0.5 bp: 92.9%, θ=1 bp: 86.1%, θ=2 bp: 73.7%, θ=2.5 bp: 68.2%, θ=3 bp: 63.1%, θ=5 bp: 46.8%

![Targets](reports/figures/target_hist.png)

### Autocorrelation (lags in s)

| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |
|---|---|---|---|---|---|---|---|---|
| 1 s return | +0.022 | -0.013 | +0.008 | +0.005 | +0.006 | -0.000 | +0.001 | +0.008 |
| y5 | +0.806 | -0.026 | -0.007 | -0.005 | -0.006 | -0.003 | -0.002 | +0.004 |
| y30 | +0.966 | +0.820 | +0.648 | +0.304 | -0.037 | -0.035 | -0.011 | +0.004 |

![Autocorrelation](reports/figures/target_acf.png)

### Spot-perp lead-lag (100 ms mid returns)

corr(perp r(t), spot r(t+k)) peaks at k = +0 ms (0.694); at k = 0: 0.694.

Within ±500 ms: -500 ms: 0.017, -400 ms: 0.019, -300 ms: 0.034, -200 ms: 0.082, -100 ms: 0.236, +0 ms: 0.694, +100 ms: 0.173, +200 ms: 0.084, +300 ms: 0.033, +400 ms: 0.013, +500 ms: 0.011.

![Lead-lag](reports/figures/spot_perp_xcorr.png)

### Event study around boundaries

Ratio = mean in a window / mean in −180…−60 s, per class. Δ = class ratio − plain-minute ratio: minute boundaries sit at the same seconds of the minute, so the within-minute cycle cancels. 95% bootstrap CI resampling whole UTC hours, paired. *No funding* drops events whose window holds a funding settlement (00, 08, 16 UTC). Trades and volume: spot aggTrade on exchange trade time T. |r|: mean |1 s spot mid return| on the `ts_local` grid (about 0.12 s after T).

**H1, last 10 s before the boundary (all boundaries)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 70 | 70 | 1.03 | +0.14 [-0.02, +0.32] | 1.05 | +0.09 [-0.15, +0.40] | -0.021 |
| 15 min | 228 | 87 | 0.82 | -0.07 [-0.13, -0.00] | 0.85 | -0.11 [-0.24, +0.04] | +0.082 |
| 5 min | 612 | 87 | 0.89 | -0.00 [-0.05, +0.05] | 0.88 | -0.07 [-0.17, +0.02] | +0.049 |
| minute | 3621 | 87 | 0.89 | reference | 0.96 | reference | +0.015 |

Rough check, minute vs :30 placebo: Δ trades -0.09 [-0.12, -0.07], Δ volume +0.01 [-0.05, +0.06]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (all boundaries)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 1.70 | +0.60 [+0.45, +0.81] | 1.48 | +0.43 [+0.25, +0.64] |
| 15 min | 1.27 | +0.17 [+0.08, +0.28] | 1.21 | +0.16 [+0.08, +0.24] |
| 5 min | 1.17 | +0.06 [+0.00, +0.12] | 1.14 | +0.09 [+0.04, +0.15] |
| minute | 1.10 | reference | 1.05 | reference |

**H1, last 10 s before the boundary (no funding)**

| class | events | hours | trades ratio | Δ trades vs minute | volume ratio | Δ volume vs minute | signed flow (BTC/s) |
|---|---|---|---|---|---|---|---|
| hourly | 61 | 61 | 1.05 | +0.16 [-0.00, +0.34] | 1.10 | +0.14 [-0.14, +0.53] | -0.012 |
| 15 min | 228 | 87 | 0.82 | -0.07 [-0.13, +0.00] | 0.85 | -0.11 [-0.24, +0.05] | +0.082 |
| 5 min | 612 | 87 | 0.89 | -0.00 [-0.05, +0.05] | 0.88 | -0.07 [-0.17, +0.01] | +0.049 |
| minute | 3594 | 87 | 0.89 | reference | 0.96 | reference | +0.015 |

Rough check, minute vs :30 placebo: Δ trades -0.10 [-0.12, -0.07], Δ volume +0.00 [-0.05, +0.06]. The :30 window sits 20–30 s after a minute burst, so this mixes the within-minute cycle in.

**First 10 s after the boundary (no funding)**

| class | trades ratio | Δ trades vs minute | \|r\| ratio | Δ \|r\| vs minute |
|---|---|---|---|---|
| hourly | 1.75 | +0.65 [+0.48, +0.87] | 1.53 | +0.49 [+0.27, +0.73] |
| 15 min | 1.27 | +0.17 [+0.07, +0.28] | 1.21 | +0.16 [+0.09, +0.26] |
| 5 min | 1.17 | +0.06 [+0.00, +0.12] | 1.14 | +0.09 [+0.03, +0.15] |
| minute | 1.10 | reference | 1.05 | reference |

The four classes side by side, ±30 s. The detailed panels below show the full −180…+60 s window, each class against its reference.

![Event study, compact](reports/figures/event_study_compact.png)

**Detailed panels**

![Event study, trades](reports/figures/event_study_trades.png)

![Event study, volume](reports/figures/event_study_volume.png)

![Event study, abs_return](reports/figures/event_study_abs_return.png)

### Mean y5 by feature decile

294,599 grid points (the baseline's rows) over 87 hours, pre-cutoff and in-sample: the deciles use all rows at once, so this describes the data, it does not test a forecast. Equal-count bins by rank; where a feature is often exactly 0, ties are split by time order, so neighbouring deciles can hold the same value. 95% bands and the spread CI resample whole UTC hours.

| feature | exact 0 | decile 1 (bp) | decile 10 (bp) | 10 − 1 (bp) [95% CI] | what the shape shows |
|---|---|---|---|---|---|
| spot_imbalance | 0% | -0.929 | +0.801 | +1.730 [+1.635, +1.826] | Steepest feature; rises steadily across all deciles |
| perp_imbalance | 0% | -0.695 | +0.578 | +1.272 [+1.161, +1.370] | Almost a straight line; a bit flatter than spot |
| spot_ofi_1s | 0% | -0.390 | +0.233 | +0.624 [+0.504, +0.735] | Rising; steepest in the outer deciles, flat in 4–8 |
| spot_ofi_5s | 0% | -0.140 | +0.036 | +0.176 [+0.009, +0.346] | Rising but levels off from decile 7; half the 1 s spread |
| perp_ofi_1s | 0% | -0.421 | +0.277 | +0.697 [+0.584, +0.805] | Like spot OFI 1 s: flat middle, steep tails |
| perp_ofi_5s | 0% | -0.199 | +0.010 | +0.209 [+0.056, +0.358] | Rising, flattening at the top; weaker than 1 s |
| spot_trade_imb_1s | 9% | -0.214 | +0.080 | +0.294 [+0.159, +0.432] | Flat around 0 in deciles 4–7 (21% exact 0), signal in tails |
| spot_trade_imb_5s | 0% | -0.008 | -0.079 | -0.071 [-0.255, +0.116] | Weakest flow feature; shallow rise, wide bands |
| perp_trade_imb_1s | 1% | -0.248 | +0.086 | +0.334 [+0.215, +0.444] | Rising, tails steeper; a bit stronger than spot |
| perp_trade_imb_5s | 0% | +0.064 | -0.124 | -0.189 [-0.339, -0.030] | Shallow steady rise; weaker than 1 s |
| spot_ret_1s | 39% | -0.204 | -0.028 | +0.176 [+0.005, +0.325] | Only the tails move (71% exact 0): same-direction on its own |
| spot_ret_1_5s | 16% | +0.178 | -0.330 | -0.508 [-0.686, -0.320] | Weak, shallow rise; decile 10 dips below 9 (bands overlap) |
| perp_ret_1s | 34% | -0.314 | +0.102 | +0.415 [+0.265, +0.568] | Like spot 1 s return: flat middle, same-direction tails |
| basis_bp | 0% | -0.352 | +0.274 | +0.625 [+0.461, +0.828] | Flat in deciles 3–9; only the extremes lean toward closing the gap |

![Mean y5 by feature decile](reports/figures/feature_deciles.png)

