## Break-even cost curve

Rule: trade the sign of the forecast when |forecast| > θ, hold for the horizon. Test rows from 13 walk-forward folds, 01 Dec 20:01:42 UTC to 05 Dec 10:24:07 UTC (first 12 h are training only).

**Assumptions**

- Enter at the spot mid at t, exit at the mid at t + h: no latency and no slippage beyond the cost. The baseline loses most of its skill when its features are 1 s late, so this is the best case.
- Cost is the whole round trip (spread crossed twice plus fees), in bp of the mid, the same for every trade; no market impact.
- Every test second with |forecast| > θ is one trade of one unit. Trades overlap (a new one can start every second while older ones are open); there is no position or capital limit.
- Gross PnL per trade = sign(forecast) × y_h, the log mid return in bp.
- Out-of-sample test folds only, pre-holdout; ridge refitted in each fold exactly as in the baseline, with the alphas from reports/alpha.md. θ fixed from config, not tuned on this curve.

| horizon | θ (bp) | model | trades | trades per test hour | hit rate | break-even round-trip cost (bp) [95% CI, hour blocks] |
|---|---|---|---|---|---|---|
| y5 | 1 | ridge | 12,484 of 251,810 | 166 | 0.601 | +1.392 [+1.246, +1.553] |
| y5 | 1 | ridge + clock | 12,686 of 251,810 | 169 | 0.599 | +1.375 [+1.234, +1.528] |
| y30 | 2.5 | ridge | 1,951 of 251,785 | 26 | 0.613 | +4.782 [+3.287, +6.641] |
| y30 | 2.5 | ridge + clock | 2,042 of 251,785 | 27 | 0.613 | +4.602 [+3.128, +6.111] |

The net curve is a straight line, mean gross per trade minus the cost, so the break-even cost is the mean gross PnL per trade.

![Break-even cost curve](reports/figures/cost_curve.png)

### Calibration of the ridge forecast

Test seconds sorted into ten equal groups by the ridge forecast; for each, the mean forecast and the mean move that followed (95% band, whole hours resampled). Equal values mean the forecast's size can be taken at face value.


**y5** (θ = 1 bp)

| decile | seconds | mean forecast (bp) | mean actual (bp) [95% CI] |
|---|---|---|---|
| 1 | 25,181 | -0.978 | -1.034 [-1.124, -0.948] |
| 2 | 25,181 | -0.639 | -0.656 [-0.731, -0.580] |
| 3 | 25,181 | -0.468 | -0.461 [-0.531, -0.396] |
| 4 | 25,181 | -0.304 | -0.371 [-0.450, -0.299] |
| 5 | 25,181 | -0.131 | -0.117 [-0.180, -0.054] |
| 6 | 25,181 | +0.049 | -0.004 [-0.070, +0.065] |
| 7 | 25,181 | +0.226 | +0.197 [+0.119, +0.269] |
| 8 | 25,181 | +0.394 | +0.337 [+0.243, +0.419] |
| 9 | 25,181 | +0.562 | +0.579 [+0.510, +0.650] |
| 10 | 25,181 | +0.878 | +0.877 [+0.778, +0.993] |

**y30** (θ = 2.5 bp)

| decile | seconds | mean forecast (bp) | mean actual (bp) [95% CI] |
|---|---|---|---|
| 1 | 25,179 | -1.639 | -1.609 [-2.057, -1.171] |
| 2 | 25,178 | -0.997 | -1.145 [-1.421, -0.871] |
| 3 | 25,179 | -0.740 | -0.906 [-1.140, -0.673] |
| 4 | 25,178 | -0.529 | -0.600 [-0.869, -0.326] |
| 5 | 25,179 | -0.320 | -0.544 [-0.794, -0.307] |
| 6 | 25,178 | -0.105 | -0.282 [-0.509, -0.073] |
| 7 | 25,179 | +0.115 | -0.111 [-0.336, +0.118] |
| 8 | 25,178 | +0.343 | -0.020 [-0.323, +0.258] |
| 9 | 25,179 | +0.590 | +0.383 [+0.130, +0.667] |
| 10 | 25,178 | +1.061 | +0.804 [+0.509, +1.095] |

![Calibration](reports/figures/calibration.png)

