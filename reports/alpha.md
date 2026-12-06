## Ridge alpha, one per target and model

Pooled out-of-sample MSE over all 13 walk-forward test folds (pre-holdout), per alpha, shown as % above that model's minimum; **bold** is the chosen alpha. Winsor bounds and scaler stay in-fold. The choice uses the folds the results are reported on, so those results are very slightly optimistic; the holdout is the clean test.

| target | model | 0.1 | 1 | 10 | 100 | 1000 | 10000 | 100000 | 1e+06 |
|---|---|---|---|---|---|---|---|---|---|
| y5 | base | 0.001 | 0.001 | 0.001 | 0.001 | **0.000** | 0.012 | 0.193 | 0.835 |
| y5 | clock | 0.001 | 0.001 | 0.001 | 0.001 | **0.000** | 0.011 | 0.180 | 0.791 |
| y30 | base | 0.010 | 0.010 | 0.010 | 0.009 | 0.008 | **0.000** | 0.038 | 0.255 |
| y30 | clock | 0.012 | 0.012 | 0.012 | 0.012 | 0.010 | **0.000** | 0.027 | 0.234 |
| abs_y5 | base | **0.000** | 0.000 | 0.000 | 0.001 | 0.015 | 0.333 | 4.120 | 26.264 |
| abs_y5 | clock | **0.000** | 0.000 | 0.000 | 0.001 | 0.015 | 0.335 | 4.132 | 26.305 |
