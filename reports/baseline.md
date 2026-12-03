## Baseline (walk-forward, pre-holdout)

93,145 usable grid points of 94,841 (kept by the gap mask, all features present), 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC. Expanding window: first test fold after 12 h, test folds of 6 h, gap 30 s purge + 60 s embargo. Ridge on 14 standardised features; scaler, winsor bounds (0.1% / 99.9%) and beta fitted in each fold; one ridge alpha per horizon (reports/alpha.md): y5 0.1, y30 10000. Metrics on raw y, out of sample only. Preliminary: rerun at freeze.

| fold | train until | test from | test to |
|---|---|---|---|
| 0 | 02 Dec 08:00:12 UTC | 02 Dec 08:01:42 UTC | 02 Dec 14:01:42 UTC |
| 1 | 02 Dec 14:00:12 UTC | 02 Dec 14:01:42 UTC | 02 Dec 20:01:42 UTC |
| 2 | 02 Dec 20:00:12 UTC | 02 Dec 20:01:42 UTC | 02 Dec 22:21:22 UTC |

### y5 (θ = 1 bp)

**All test folds pooled**

| all | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| all | zero | 50,351 | 0.0000 | - | - | - (18,933) | 1.733 |
| all | naive perp beta | 50,351 | 0.0115 | 0.110 | 0.198 | 0.578 (18,933) | 1.723 |
| all | ridge | 50,351 | 0.0622 | 0.250 | 0.345 | 0.679 (18,933) | 1.678 |

**Per fold**

| fold | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 0 | zero | 21,356 | 0.0000 | - | - | - (6,797) | 1.461 |
| 0 | naive perp beta | 21,356 | 0.0111 | 0.111 | 0.218 | 0.583 (6,797) | 1.453 |
| 0 | ridge | 21,356 | 0.0698 | 0.277 | 0.388 | 0.699 (6,797) | 1.409 |
| 1 | zero | 20,728 | 0.0000 | - | - | - (9,446) | 2.033 |
| 1 | naive perp beta | 20,728 | 0.0120 | 0.111 | 0.181 | 0.576 (9,446) | 2.021 |
| 1 | ridge | 20,728 | 0.0560 | 0.241 | 0.308 | 0.660 (9,446) | 1.975 |
| 2 | zero | 8,267 | 0.0000 | - | - | - (2,690) | 1.552 |
| 2 | naive perp beta | 8,267 | 0.0107 | 0.105 | 0.205 | 0.574 (2,690) | 1.544 |
| 2 | ridge | 8,267 | 0.0715 | 0.267 | 0.363 | 0.695 (2,690) | 1.495 |

**Per day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 02 Dec | zero | 50,351 | 0.0000 | - | - | - (18,933) | 1.733 |
| 02 Dec | naive perp beta | 50,351 | 0.0115 | 0.110 | 0.198 | 0.578 (18,933) | 1.723 |
| 02 Dec | ridge | 50,351 | 0.0622 | 0.250 | 0.345 | 0.679 (18,933) | 1.678 |

**Directional accuracy by θ (pooled)**

| model | θ=0.5 bp | θ=1 bp | θ=1.5 bp | θ=2 bp |
|---|---|---|---|---|
| naive perp beta | 0.578 (26,748) | 0.578 (18,933) | 0.577 (12,811) | 0.578 (8,505) |
| ridge | 0.683 (26,748) | 0.679 (18,933) | 0.681 (12,811) | 0.670 (8,505) |

**Ridge per fold: naive beta, standardised coefficients**

| feature | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| naive beta | 0.334 | 0.309 | 0.291 |
| spot_imbalance | +0.225 | +0.229 | +0.237 |
| perp_imbalance | +0.191 | +0.180 | +0.193 |
| spot_ofi_1s | +0.046 | +0.047 | +0.035 |
| spot_ofi_5s | +0.027 | +0.042 | +0.047 |
| perp_ofi_1s | -0.021 | -0.029 | -0.048 |
| perp_ofi_5s | +0.056 | +0.081 | +0.107 |
| spot_trade_imb_1s | +0.007 | +0.007 | +0.003 |
| spot_trade_imb_5s | +0.007 | +0.007 | +0.007 |
| perp_trade_imb_1s | +0.034 | +0.030 | +0.015 |
| perp_trade_imb_5s | -0.030 | -0.015 | -0.003 |
| spot_ret_1s | -0.094 | -0.128 | -0.139 |
| spot_ret_1_5s | -0.012 | -0.064 | -0.121 |
| perp_ret_1s | +0.068 | +0.087 | +0.121 |
| basis_bp | +0.055 | +0.037 | +0.034 |

### y30 (θ = 2.5 bp)

**All test folds pooled**

| all | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| all | zero | 50,326 | 0.0000 | - | - | - (23,411) | 4.400 |
| all | naive perp beta | 50,326 | 0.0013 | 0.043 | 0.070 | 0.530 (23,411) | 4.397 |
| all | ridge | 50,326 | 0.0117 | 0.112 | 0.132 | 0.578 (23,411) | 4.374 |

**Per fold**

| fold | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 0 | zero | 21,356 | 0.0000 | - | - | - (8,672) | 3.766 |
| 0 | naive perp beta | 21,356 | 0.0017 | 0.048 | 0.080 | 0.536 (8,672) | 3.763 |
| 0 | ridge | 21,356 | 0.0207 | 0.169 | 0.175 | 0.601 (8,672) | 3.727 |
| 1 | zero | 20,728 | 0.0000 | - | - | - (10,989) | 5.083 |
| 1 | naive perp beta | 20,728 | 0.0005 | 0.037 | 0.056 | 0.525 (10,989) | 5.081 |
| 1 | ridge | 20,728 | 0.0051 | 0.082 | 0.100 | 0.555 (10,989) | 5.069 |
| 2 | zero | 8,242 | 0.0000 | - | - | - (3,750) | 4.060 |
| 2 | naive perp beta | 8,242 | 0.0034 | 0.058 | 0.089 | 0.534 (3,750) | 4.053 |
| 2 | ridge | 8,242 | 0.0173 | 0.126 | 0.151 | 0.597 (3,750) | 4.025 |

**Per day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 02 Dec | zero | 50,326 | 0.0000 | - | - | - (23,411) | 4.400 |
| 02 Dec | naive perp beta | 50,326 | 0.0013 | 0.043 | 0.070 | 0.530 (23,411) | 4.397 |
| 02 Dec | ridge | 50,326 | 0.0117 | 0.112 | 0.132 | 0.578 (23,411) | 4.374 |

**Directional accuracy by θ (pooled)**

| model | θ=1 bp | θ=2 bp | θ=2.5 bp | θ=3 bp | θ=5 bp |
|---|---|---|---|---|---|
| naive perp beta | 0.523 (38,317) | 0.528 (27,733) | 0.530 (23,411) | 0.533 (19,642) | 0.534 (9,462) |
| ridge | 0.563 (38,317) | 0.574 (27,733) | 0.578 (23,411) | 0.580 (19,642) | 0.582 (9,462) |

**Ridge per fold: naive beta, standardised coefficients**

| feature | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| naive beta | 0.433 | 0.385 | 0.321 |
| spot_imbalance | +0.308 | +0.316 | +0.274 |
| perp_imbalance | +0.239 | +0.239 | +0.262 |
| spot_ofi_1s | +0.020 | +0.027 | +0.023 |
| spot_ofi_5s | +0.016 | +0.038 | +0.014 |
| perp_ofi_1s | +0.024 | +0.025 | +0.025 |
| perp_ofi_5s | +0.106 | +0.136 | +0.140 |
| spot_trade_imb_1s | +0.006 | +0.007 | +0.003 |
| spot_trade_imb_5s | -0.003 | -0.011 | -0.023 |
| perp_trade_imb_1s | +0.010 | +0.017 | +0.016 |
| perp_trade_imb_5s | -0.004 | -0.049 | -0.038 |
| spot_ret_1s | -0.033 | -0.064 | -0.083 |
| spot_ret_1_5s | -0.031 | -0.065 | -0.076 |
| perp_ret_1s | -0.004 | -0.009 | +0.009 |
| basis_bp | +0.107 | +0.096 | +0.073 |

![Baseline per fold](reports/figures/baseline_folds.png)


### Feature delay

The same ridge, with every feature taken from d seconds before t, as if it reached the model late. Pooled R²_zero over all test folds, on the rows that have features at every delay. Whole seconds only: the features are built on the 1 s grid.

| target | d = 0 s | d = 1 s | d = 2 s | d = 3 s | d = 5 s | d = 10 s |
|---|---|---|---|---|---|---|
| y5 | 0.0627 | 0.0198 | 0.0081 | 0.0036 | 0.0002 | -0.0006 |
| y30 | 0.0119 | 0.0035 | 0.0012 | 0.0001 | -0.0007 | -0.0007 |
