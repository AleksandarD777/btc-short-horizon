## Ridge alpha, one per target and model

Pooled out-of-sample MSE over all 3 walk-forward test folds (pre-holdout), per alpha, shown as % above that model's minimum; **bold** is the chosen alpha. Winsor bounds and scaler stay in-fold. The choice uses the folds the results are reported on, so those results are very slightly optimistic; the holdout is the clean test.

| target | model | 0.1 | 1 | 10 | 100 | 1000 | 10000 | 100000 | 1e+06 |
|---|---|---|---|---|---|---|---|---|---|
| y5 | base | **0.000** | 0.000 | 0.000 | 0.004 | 0.038 | 0.267 | 1.721 | 4.987 |
| y5 | clock | **0.000** | 0.000 | 0.000 | 0.004 | 0.037 | 0.252 | 1.513 | 4.703 |
| y30 | base | 0.021 | 0.021 | 0.021 | 0.021 | 0.018 | **0.000** | 0.138 | 0.809 |
| y30 | clock | 0.196 | 0.196 | 0.196 | 0.195 | 0.185 | 0.105 | **0.000** | 0.585 |
| abs_y5 | base | **0.000** | 0.000 | 0.002 | 0.015 | 0.145 | 1.039 | 6.021 | 15.544 |
| abs_y5 | clock | **0.000** | 0.000 | 0.001 | 0.015 | 0.145 | 1.039 | 6.032 | 15.609 |
