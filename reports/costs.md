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
| y5 | 1 | ridge | 121 of 50,351 | 8 | 0.760 | 1.265 [0.972, 1.564] |
| y5 | 1 | ridge + clock | 184 of 50,351 | 12 | 0.717 | 1.001 [0.559, 1.415] |
| y30 | 2.5 | ridge | 2 of 50,326 | 0 | 0.000 | -10.546 [-20.316, -0.776] |
| y30 | 2.5 | ridge + clock | 0 of 50,326 | 0 | nan | nan [nan, nan] |

The net curve is a straight line, mean gross per trade minus the cost, so the break-even cost is the mean gross PnL per trade.

![Break-even cost curve](reports/figures/cost_curve.png)

