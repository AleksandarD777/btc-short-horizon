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
| y5 | 1 | ridge | 142 of 51,001 | 9 | 0.761 | 1.380 [0.496, 2.180] |
| y5 | 1 | ridge + clock | 211 of 51,001 | 14 | 0.711 | 0.978 [0.291, 1.726] |
| y30 | 2.5 | ridge | 11 of 50,976 | 1 | 0.091 | -4.217 [-6.335, 1.465] |
| y30 | 2.5 | ridge + clock | 5 of 50,976 | 0 | 0.400 | 0.176 [-6.585, 8.835] |

The net curve is a straight line, mean gross per trade minus the cost, so the break-even cost is the mean gross PnL per trade.

![Break-even cost curve](reports/figures/cost_curve.png)

