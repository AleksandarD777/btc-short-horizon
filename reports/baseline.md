## Baseline (walk-forward, pre-holdout)

94,206 usable grid points of 94,841 (kept by the gap mask, all features present), 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC. Expanding window: first test fold after 12 h, test folds of 6 h, gap 30 s purge + 60 s embargo. Ridge on 14 standardised features; scaler, winsor bounds (0.1% / 99.9%), alpha and beta fitted in each fold. Metrics on raw y, out of sample only. Preliminary: rerun at freeze.

| fold | train until | test from | test to |
|---|---|---|---|
| 0 | 02 Dec 08:00:12 UTC | 02 Dec 08:01:42 UTC | 02 Dec 14:01:42 UTC |
| 1 | 02 Dec 14:00:12 UTC | 02 Dec 14:01:42 UTC | 02 Dec 20:01:42 UTC |
| 2 | 02 Dec 20:00:12 UTC | 02 Dec 20:01:42 UTC | 02 Dec 22:21:22 UTC |

### y5 (θ = 1 bp)

**All test folds pooled**

| all | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| all | zero | 51,001 | 0.0000 | - | - | - (19,297) | 1.793 |
| all | naive perp beta | 51,001 | 0.0112 | 0.107 | 0.196 | 0.577 (19,297) | 1.783 |
| all | ridge | 51,001 | 0.0575 | 0.240 | 0.339 | 0.677 (19,297) | 1.740 |

**Per fold**

| fold | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 0 | zero | 21,600 | 0.0000 | - | - | - (6,876) | 1.471 |
| 0 | naive perp beta | 21,600 | 0.0099 | 0.105 | 0.217 | 0.582 (6,876) | 1.464 |
| 0 | ridge | 21,600 | 0.0667 | 0.269 | 0.385 | 0.697 (6,876) | 1.421 |
| 1 | zero | 21,025 | 0.0000 | - | - | - (9,644) | 2.119 |
| 1 | naive perp beta | 21,025 | 0.0124 | 0.112 | 0.179 | 0.575 (9,644) | 2.106 |
| 1 | ridge | 21,025 | 0.0499 | 0.230 | 0.302 | 0.658 (9,644) | 2.066 |
| 2 | zero | 8,376 | 0.0000 | - | - | - (2,777) | 1.646 |
| 2 | naive perp beta | 8,376 | 0.0091 | 0.097 | 0.200 | 0.572 (2,777) | 1.639 |
| 2 | ridge | 8,376 | 0.0703 | 0.264 | 0.359 | 0.692 (2,777) | 1.588 |

**Per day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 02 Dec | zero | 51,001 | 0.0000 | - | - | - (19,297) | 1.793 |
| 02 Dec | naive perp beta | 51,001 | 0.0112 | 0.107 | 0.196 | 0.577 (19,297) | 1.783 |
| 02 Dec | ridge | 51,001 | 0.0575 | 0.240 | 0.339 | 0.677 (19,297) | 1.740 |

**Directional accuracy by θ (pooled)**

| model | θ=0.5 bp | θ=1 bp | θ=1.5 bp | θ=2 bp |
|---|---|---|---|---|
| naive perp beta | 0.577 (27,186) | 0.577 (19,297) | 0.576 (13,106) | 0.576 (8,748) |
| ridge | 0.681 (27,186) | 0.677 (19,297) | 0.678 (13,106) | 0.666 (8,748) |

**Ridge per fold: alpha, naive beta, standardised coefficients**

| feature | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| alpha | 10000 | 10000 | 0.1 |
| naive beta | 0.320 | 0.285 | 0.277 |
| spot_imbalance | +0.194 | +0.209 | +0.245 |
| perp_imbalance | +0.164 | +0.159 | +0.182 |
| spot_ofi_1s | +0.031 | +0.041 | +0.057 |
| spot_ofi_5s | +0.024 | +0.031 | +0.029 |
| perp_ofi_1s | +0.011 | +0.010 | -0.045 |
| perp_ofi_5s | +0.040 | +0.059 | +0.124 |
| spot_trade_imb_1s | +0.003 | +0.004 | +0.007 |
| spot_trade_imb_5s | -0.005 | -0.011 | -0.011 |
| perp_trade_imb_1s | +0.019 | +0.031 | +0.019 |
| perp_trade_imb_5s | +0.016 | +0.034 | +0.071 |
| spot_ret_1s | -0.033 | -0.069 | -0.147 |
| spot_ret_1_5s | -0.003 | -0.037 | -0.134 |
| perp_ret_1s | +0.022 | +0.020 | +0.094 |
| basis_bp | +0.059 | +0.043 | +0.025 |

### y30 (θ = 2.5 bp)

**All test folds pooled**

| all | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| all | zero | 50,976 | 0.0000 | - | - | - (23,864) | 4.562 |
| all | naive perp beta | 50,976 | 0.0011 | 0.043 | 0.070 | 0.531 (23,864) | 4.560 |
| all | ridge | 50,976 | 0.0109 | 0.104 | 0.126 | 0.576 (23,864) | 4.538 |

**Per fold**

| fold | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 0 | zero | 21,600 | 0.0000 | - | - | - (8,790) | 3.769 |
| 0 | naive perp beta | 21,600 | 0.0013 | 0.046 | 0.079 | 0.536 (8,790) | 3.767 |
| 0 | ridge | 21,600 | 0.0204 | 0.152 | 0.163 | 0.597 (8,790) | 3.730 |
| 1 | zero | 21,025 | 0.0000 | - | - | - (11,238) | 5.318 |
| 1 | naive perp beta | 21,025 | 0.0004 | 0.037 | 0.055 | 0.525 (11,238) | 5.317 |
| 1 | ridge | 21,025 | 0.0043 | 0.070 | 0.086 | 0.555 (11,238) | 5.306 |
| 2 | zero | 8,351 | 0.0000 | - | - | - (3,836) | 4.372 |
| 2 | naive perp beta | 8,351 | 0.0036 | 0.059 | 0.092 | 0.535 (3,836) | 4.364 |
| 2 | ridge | 8,351 | 0.0168 | 0.123 | 0.152 | 0.592 (3,836) | 4.335 |

**Per day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 02 Dec | zero | 50,976 | 0.0000 | - | - | - (23,864) | 4.562 |
| 02 Dec | naive perp beta | 50,976 | 0.0011 | 0.043 | 0.070 | 0.531 (23,864) | 4.560 |
| 02 Dec | ridge | 50,976 | 0.0109 | 0.104 | 0.126 | 0.576 (23,864) | 4.538 |

**Directional accuracy by θ (pooled)**

| model | θ=1 bp | θ=2 bp | θ=2.5 bp | θ=3 bp | θ=5 bp |
|---|---|---|---|---|---|
| naive perp beta | 0.523 (38,906) | 0.528 (28,221) | 0.531 (23,864) | 0.533 (20,046) | 0.534 (9,753) |
| ridge | 0.562 (38,906) | 0.573 (28,221) | 0.576 (23,864) | 0.577 (20,046) | 0.581 (9,753) |

**Ridge per fold: alpha, naive beta, standardised coefficients**

| feature | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| alpha | 10000 | 100000 | 10000 |
| naive beta | 0.452 | 0.410 | 0.345 |
| spot_imbalance | +0.339 | +0.165 | +0.293 |
| perp_imbalance | +0.242 | +0.136 | +0.255 |
| spot_ofi_1s | +0.016 | +0.034 | +0.032 |
| spot_ofi_5s | -0.016 | +0.041 | -0.005 |
| perp_ofi_1s | +0.015 | +0.036 | +0.023 |
| perp_ofi_5s | +0.097 | +0.063 | +0.142 |
| spot_trade_imb_1s | +0.008 | +0.003 | +0.004 |
| spot_trade_imb_5s | +0.014 | +0.009 | +0.010 |
| perp_trade_imb_1s | +0.027 | +0.019 | +0.037 |
| perp_trade_imb_5s | +0.080 | +0.033 | +0.047 |
| spot_ret_1s | -0.030 | -0.002 | -0.089 |
| spot_ret_1_5s | -0.013 | +0.013 | -0.068 |
| perp_ret_1s | +0.001 | +0.019 | +0.009 |
| basis_bp | +0.080 | +0.060 | +0.042 |

![Baseline per fold](reports/figures/baseline_folds.png)

