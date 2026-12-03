## Step 7: does the clock add to the baseline?

93,145 usable grid points, 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC, same walk-forward as the baseline (3 test folds, 30 s purge + 60 s embargo, everything fitted in-fold). Clock: one flag, 1 for the 60 s from each 5 min boundary (hourly and 15 min ones included), plus flag × spot_imbalance, perp_imbalance, spot_ofi_1s, perp_ofi_1s. Both ridges use the same rows; each has its own alpha, picked once on all test folds pooled (reports/alpha.md). Gain = R²_zero(ridge + clock) − R²_zero(ridge), in percentage points, with 95% bands resampling whole UTC hours. Diebold–Mariano: t on the squared-error difference, Newey–West lag 5 (label overlap) and 60 (whole window after a boundary); positive favours the clock. Where the two lags disagree, the hour-block band is the one to trust. Preliminary: rerun at freeze.

### y5 (θ = 1 bp; alpha 0.1 ridge, 0.1 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 9,981 | 0.0643 | 0.0634 | -0.08 [-0.53, +0.33] | -0.09 [-0.57, +0.33] | -0.52 (0.604) / -0.47 (0.636) | 0.254 → 0.255 | 0.691 → 0.691 |
|   after hourly | 840 | 0.1013 | 0.1145 | +1.32 [-0.44, +2.74] | +1.47 [-0.58, +3.29] | +2.10 (0.036) / +1.46 (0.144) | 0.303 → 0.305 | 0.710 → 0.724 |
|   after 15 min | 2,400 | 0.0739 | 0.0680 | -0.59 [-1.16, -0.24] | -0.64 [-1.26, -0.26] | -1.84 (0.065) / -2.01 (0.045) | 0.275 → 0.273 | 0.680 → 0.677 |
|   after 5 min | 6,741 | 0.0559 | 0.0550 | -0.09 [-0.57, +0.31] | -0.10 [-0.64, +0.26] | -0.46 (0.642) / -0.47 (0.641) | 0.236 → 0.238 | 0.692 → 0.691 |
| away | 40,370 | 0.0616 | 0.0609 | -0.07 [-0.12, -0.01] | -0.07 [-0.14, +0.00] | -2.86 (0.004) / -2.60 (0.009) | 0.248 → 0.248 | 0.676 → 0.675 |
| all | 50,351 | 0.0622 | 0.0615 | -0.07 [-0.17, +0.03] | -0.08 [-0.19, +0.02] | -1.74 (0.081) / -1.63 (0.104) | 0.250 → 0.248 | 0.679 → 0.678 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,260 | +0.29 [-1.10, +1.09] | +0.79 (0.428) / +0.67 (0.500) |
| 1 | 4,101 | -0.18 [-0.47, -0.00] | -0.90 (0.367) / -0.89 (0.372) |
| 2 | 1,620 | -0.54 [-3.57, +0.31] | -1.55 (0.122) / -1.21 (0.226) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.039 | -0.026 | -0.014 |
| flag × spot_imbalance | +0.016 | +0.034 | +0.021 |
| flag × perp_imbalance | +0.036 | +0.010 | +0.012 |
| flag × spot_ofi_1s | -0.013 | -0.007 | +0.006 |
| flag × perp_ofi_1s | +0.003 | +0.007 | -0.006 |

### y30 (θ = 2.5 bp; alpha 10000 ridge, 100000 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 9,974 | 0.0121 | 0.0116 | -0.05 [-0.44, +0.33] | -0.05 [-0.42, +0.37] | -0.35 (0.729) / -0.22 (0.828) | 0.112 → 0.118 | 0.579 → 0.584 |
|   after hourly | 840 | 0.0277 | 0.0379 | +1.02 [-1.01, +2.07] | +1.05 [-0.90, +2.16] | +1.91 (0.056) / +1.15 (0.250) | 0.139 → 0.133 | 0.583 → 0.585 |
|   after 15 min | 2,400 | 0.0174 | 0.0065 | -1.09 [-1.74, -0.48] | -1.11 [-1.76, -0.51] | -3.76 (0.000) / -2.62 (0.009) | 0.131 → 0.123 | 0.571 → 0.570 |
|   after 5 min | 6,734 | 0.0073 | 0.0083 | +0.10 [-0.30, +0.50] | +0.10 [-0.27, +0.50] | +0.57 (0.567) / +0.38 (0.703) | 0.094 → 0.106 | 0.582 → 0.589 |
| away | 40,352 | 0.0115 | 0.0097 | -0.18 [-0.61, +0.14] | -0.19 [-0.62, +0.13] | -1.72 (0.086) / -1.21 (0.224) | 0.112 → 0.105 | 0.578 → 0.572 |
| all | 50,326 | 0.0117 | 0.0101 | -0.15 [-0.46, +0.11] | -0.16 [-0.54, +0.10] | -1.72 (0.085) / -1.21 (0.226) | 0.112 → 0.101 | 0.578 → 0.574 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,260 | +0.58 [-0.29, +1.23] | +1.87 (0.061) / +1.04 (0.298) |
| 1 | 4,101 | -0.38 [-0.92, -0.09] | -1.98 (0.048) / -1.43 (0.153) |
| 2 | 1,613 | -0.18 [-1.55, +0.44] | -0.60 (0.551) / -0.40 (0.688) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.054 | -0.058 | -0.021 |
| flag × spot_imbalance | +0.072 | +0.079 | +0.066 |
| flag × perp_imbalance | +0.076 | +0.076 | +0.073 |
| flag × spot_ofi_1s | +0.003 | +0.000 | -0.001 |
| flag × perp_ofi_1s | +0.008 | +0.010 | +0.010 |

### Supporting: the flag and the size of moves, |y5|

Ridge forecast of |y5| (bp) from a volatility baseline: abs_ret_60s and trade_rate_60s (mean |1 s spot return| and spot trades per second, both over the last 60 s), against the same plus the flag. Same folds and in-fold fitting.

- Mean |y5|: 1.133 bp near boundaries, 1.016 bp away (test rows, before any baseline).
- RMSE: 1.2858 bp (volatility baseline) → 1.2853 bp (+ flag).
- MSE cut, all rows (n = 50,351): +0.07 [-0.12, +0.30] %, DM t lag 5 / 60 +0.90 (0.371) / +0.69 (0.492).
- MSE cut, near rows (n = 9,981): +0.89 [-0.83, +1.98] %, DM t lag 5 / 60 +2.87 (0.004) / +2.08 (0.038).
- Flag coefficient (bp of |y5| when the flag is on), per fold: fold 0: +0.160, fold 1: +0.142, fold 2: +0.139.
- Alpha: 0.1 (volatility baseline), 0.1 (+ flag).

### Sensitivity: one shared alpha at both ends of the range

The same alpha for both ridges, so only the clock terms differ. Gain in R²_zero percentage points, 95% bands resampling whole hours.

| target | alpha | near | after hourly | all |
|---|---|---|---|---|
| y5 | 1 | -0.08 [-0.50, +0.27] | +1.32 [-0.50, +2.74] | -0.07 [-0.17, +0.02] |
| y5 | 10000 | +0.13 [-0.34, +0.67] | +1.58 [-0.43, +3.26] | -0.06 [-0.19, +0.06] |
| y30 | 1 | -1.14 [-2.14, +0.02] | +1.93 [-3.27, +4.57] | -0.33 [-0.52, -0.12] |
| y30 | 10000 | -0.79 [-1.77, +0.35] | +1.85 [-3.08, +4.18] | -0.26 [-0.44, -0.05] |

![Clock gain](reports/figures/clock_gain.png)

