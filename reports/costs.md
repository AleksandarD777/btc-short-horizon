## Break-even cost curve

Rule: trade the sign of the forecast when |forecast| > θ, hold for the horizon. Test rows from 3 walk-forward folds, 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC (first 12 h are training only). Preliminary: rerun at freeze.

**Assumptions**

- Enter at the spot mid at t, exit at the mid at t + h: no latency and no slippage beyond the cost. The baseline loses most of its skill when its features are 1 s late, so this is the best case.
- Cost is the whole round trip (spread crossed twice plus fees), in bp of the mid, the same for every trade; no market impact.
- Every test second with |forecast| > θ is one trade of one unit. Trades overlap (a new one can start every second while older ones are open); there is no position or capital limit.
- Gross PnL per trade = sign(forecast) × y_h, the log mid return in bp.
- Out-of-sample test folds only, pre-holdout; ridge refitted in each fold exactly as in the baseline, with the alphas from reports/alpha.md. θ fixed from config, not tuned on this curve.

| horizon | θ (bp) | model | trades | trades per test hour | hit rate | break-even round-trip cost (bp) [95% CI, hour blocks] |
|---|---|---|---|---|---|---|
| y5 | 1 | ridge | 121 of 50,351 | 8 | 0.760 | +1.265 [+0.972, +1.564] |
| y5 | 1 | ridge + clock | 184 of 50,351 | 12 | 0.717 | +1.001 [+0.559, +1.415] |
| y30 | 2.5 | ridge | 2 of 50,326 | 0 | 0.000 | -10.546 [-20.316, -0.776] |
| y30 | 2.5 | ridge + clock | 0 of 50,326 | 0 | nan | - |

The net curve is a straight line, mean gross per trade minus the cost, so the break-even cost is the mean gross PnL per trade.

![Break-even cost curve](reports/figures/cost_curve.png)

### Calibration of the ridge forecast

Test seconds sorted into ten equal groups by the ridge forecast; for each, the mean forecast and the mean move that followed (95% band, whole hours resampled). Equal values mean the forecast's size can be taken at face value.


**y5** (θ = 1 bp)

| decile | seconds | mean forecast (bp) | mean actual (bp) [95% CI] |
|---|---|---|---|
| 1 | 5,036 | -0.680 | -0.793 [-0.868, -0.715] |
| 2 | 5,035 | -0.496 | -0.497 [-0.557, -0.437] |
| 3 | 5,035 | -0.367 | -0.324 [-0.381, -0.269] |
| 4 | 5,035 | -0.232 | -0.216 [-0.275, -0.158] |
| 5 | 5,035 | -0.085 | -0.102 [-0.168, -0.047] |
| 6 | 5,035 | +0.067 | +0.037 [-0.030, +0.101] |
| 7 | 5,035 | +0.224 | +0.202 [+0.120, +0.282] |
| 8 | 5,035 | +0.376 | +0.374 [+0.264, +0.488] |
| 9 | 5,035 | +0.516 | +0.478 [+0.386, +0.581] |
| 10 | 5,035 | +0.701 | +0.640 [+0.560, +0.744] |

**y30** (θ = 2.5 bp)

| decile | seconds | mean forecast (bp) | mean actual (bp) [95% CI] |
|---|---|---|---|
| 1 | 5,033 | -0.954 | -0.927 [-1.282, -0.615] |
| 2 | 5,033 | -0.662 | -0.659 [-1.061, -0.341] |
| 3 | 5,032 | -0.481 | -0.459 [-0.658, -0.250] |
| 4 | 5,033 | -0.299 | -0.443 [-0.652, -0.229] |
| 5 | 5,032 | -0.103 | -0.277 [-0.435, -0.132] |
| 6 | 5,033 | +0.099 | -0.013 [-0.301, +0.249] |
| 7 | 5,033 | +0.308 | +0.102 [-0.240, +0.400] |
| 8 | 5,032 | +0.511 | +0.381 [+0.137, +0.647] |
| 9 | 5,033 | +0.713 | +0.346 [+0.065, +0.685] |
| 10 | 5,032 | +0.983 | +0.735 [+0.360, +1.147] |

![Calibration](reports/figures/calibration.png)

