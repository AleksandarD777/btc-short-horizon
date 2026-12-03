## Ridge alpha, one per target and model

Pooled out-of-sample MSE over all 3 walk-forward test folds (pre-holdout), per alpha, shown as % above that model's minimum; **bold** is the chosen alpha. Winsor bounds and scaler stay in-fold. The choice uses the folds the results are reported on, so those results are very slightly optimistic; the holdout is the clean test.

| target | model | 0.1 | 1 | 10 | 100 | 1000 | 10000 | 100000 | 1e+06 |
|---|---|---|---|---|---|---|---|---|---|
| y5 | base | **0.000** | 0.000 | 0.000 | 0.004 | 0.036 | 0.272 | 1.668 | 4.762 |
| y5 | clock | **0.000** | 0.000 | 0.000 | 0.004 | 0.034 | 0.255 | 1.470 | 4.495 |
| y30 | base | 0.069 | 0.069 | 0.069 | 0.067 | 0.055 | **0.000** | 0.085 | 0.668 |
| y30 | clock | 0.253 | 0.253 | 0.253 | 0.251 | 0.233 | 0.131 | **0.000** | 0.499 |
| abs_y5 | base | **0.000** | 0.000 | 0.002 | 0.016 | 0.145 | 0.951 | 5.593 | 15.155 |
| abs_y5 | clock | **0.000** | 0.000 | 0.002 | 0.016 | 0.147 | 0.958 | 5.661 | 15.337 |
