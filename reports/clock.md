## Step 7: does the clock add to the baseline?

94,206 usable grid points, 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC, same walk-forward as the baseline (3 test folds, 30 s purge + 60 s embargo, everything fitted in-fold). Clock: one flag, 1 for the 60 s from each 5 min boundary (hourly and 15 min ones included), plus flag × spot_imbalance, perp_imbalance, spot_ofi_1s, perp_ofi_1s. Both ridges use the same rows and alpha grid; alpha is chosen separately for each. Gain = R²_zero(ridge + clock) − R²_zero(ridge), in percentage points, with 95% bands resampling whole UTC hours. Diebold–Mariano: t on the squared-error difference, Newey–West lag 5 (label overlap) and 60 (whole window after a boundary); positive favours the clock. Where the two lags disagree, the hour-block band is the one to trust. Preliminary: rerun at freeze.

### y5 (θ = 1 bp)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,200 | 0.0608 | 0.0619 | +0.11 [-0.30, +0.53] | +0.12 [-0.32, +0.56] | +0.79 (0.431) / +0.75 (0.454) | 0.250 → 0.251 | 0.690 → 0.695 |
|   after hourly | 840 | 0.1025 | 0.1176 | +1.51 [-0.44, +3.08] | +1.68 [-0.56, +3.79] | +2.21 (0.027) / +1.49 (0.135) | 0.310 → 0.312 | 0.722 → 0.729 |
|   after 15 min | 2,520 | 0.0653 | 0.0645 | -0.08 [-0.46, +0.22] | -0.08 [-0.53, +0.29] | -0.31 (0.754) / -0.36 (0.719) | 0.269 → 0.262 | 0.675 → 0.679 |
|   after 5 min | 6,840 | 0.0535 | 0.0540 | +0.04 [-0.46, +0.44] | +0.05 [-0.51, +0.42] | +0.24 (0.812) / +0.25 (0.802) | 0.232 → 0.235 | 0.691 → 0.695 |
| away | 40,801 | 0.0564 | 0.0555 | -0.09 [-0.13, -0.04] | -0.09 [-0.14, -0.05] | -3.99 (0.000) / -3.70 (0.000) | 0.238 → 0.237 | 0.673 → 0.671 |
| all | 51,001 | 0.0575 | 0.0571 | -0.04 [-0.14, +0.07] | -0.04 [-0.16, +0.07] | -0.90 (0.370) / -0.86 (0.388) | 0.240 → 0.239 | 0.677 → 0.676 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.59 [-0.99, +1.56] | +1.52 (0.128) / +1.27 (0.204) |
| 1 | 4,200 | +0.03 [-0.23, +0.19] | +0.16 (0.870) / +0.17 (0.862) |
| 2 | 1,680 | -0.28 [-3.34, +0.11] | -1.06 (0.291) / -1.06 (0.290) |

**Clock coefficients per fold** (standardised; alpha chosen in-fold)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| alpha | 10000 | 10000 | 0.1 |
| flag | -0.031 | -0.020 | -0.006 |
| flag × spot_imbalance | +0.031 | +0.045 | +0.031 |
| flag × perp_imbalance | +0.035 | +0.013 | +0.002 |
| flag × spot_ofi_1s | -0.004 | +0.001 | +0.020 |
| flag × perp_ofi_1s | -0.005 | -0.002 | -0.012 |

### y30 (θ = 2.5 bp)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,193 | 0.0112 | 0.0097 | -0.15 [-0.69, +0.57] | -0.15 [-0.65, +0.61] | -0.63 (0.531) / -0.40 (0.686) | 0.108 → 0.126 | 0.577 → 0.581 |
|   after hourly | 840 | 0.0315 | 0.0488 | +1.73 [-2.01, +3.61] | +1.78 [-1.68, +3.86] | +1.70 (0.089) / +1.07 (0.284) | 0.145 → 0.145 | 0.564 → 0.578 |
|   after 15 min | 2,520 | 0.0133 | 0.0038 | -0.95 [-2.08, -0.29] | -0.96 [-2.07, -0.26] | -2.23 (0.025) / -1.79 (0.073) | 0.120 → 0.126 | 0.565 → 0.563 |
|   after 5 min | 6,833 | 0.0071 | 0.0056 | -0.14 [-0.92, +0.92] | -0.14 [-0.93, +0.98] | -0.49 (0.623) / -0.32 (0.749) | 0.090 → 0.115 | 0.584 → 0.589 |
| away | 40,783 | 0.0108 | 0.0099 | -0.09 [-0.22, +0.01] | -0.09 [-0.22, +0.01] | -1.88 (0.060) / -1.24 (0.213) | 0.103 → 0.102 | 0.576 → 0.574 |
| all | 50,976 | 0.0109 | 0.0098 | -0.10 [-0.24, +0.04] | -0.10 [-0.24, +0.04] | -1.50 (0.133) / -1.03 (0.303) | 0.104 → 0.101 | 0.576 → 0.576 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.72 [-1.54, +2.03] | +0.95 (0.342) / +0.59 (0.555) |
| 1 | 4,200 | -0.61 [-0.94, -0.48] | -2.76 (0.006) / -1.98 (0.048) |
| 2 | 1,673 | +0.12 [-1.17, +0.30] | +0.65 (0.517) / +0.59 (0.558) |

**Clock coefficients per fold** (standardised; alpha chosen in-fold)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| alpha | 10000 | 100000 | 100000 |
| flag | -0.140 | -0.048 | +0.000 |
| flag × spot_imbalance | +0.117 | +0.081 | +0.067 |
| flag × perp_imbalance | +0.144 | +0.074 | +0.069 |
| flag × spot_ofi_1s | -0.039 | +0.001 | +0.002 |
| flag × perp_ofi_1s | -0.018 | +0.013 | +0.013 |

### Supporting: the flag and the size of moves, |y5|

Ridge forecast of |y5| (bp) from a volatility baseline: abs_ret_60s and trade_rate_60s (mean |1 s spot return| and spot trades per second, both over the last 60 s), against the same plus the flag. Same folds and in-fold fitting.

- Mean |y5|: 1.127 bp near boundaries, 0.939 bp away (descriptive, before any baseline).
- RMSE: 1.3418 bp (volatility baseline) → 1.3406 bp (+ flag).
- MSE cut, all rows (n = 51,001): +0.18 [-0.02, +0.36] %, DM t lag 5 / 60 +2.14 (0.032) / +1.51 (0.131).
- MSE cut, near rows (n = 10,200): +1.05 [-0.55, +1.98] %, DM t lag 5 / 60 +3.58 (0.000) / +2.37 (0.018).
- Flag coefficient (bp of |y5| when the flag is on), per fold: fold 0: +0.158, fold 1: +0.148, fold 2: +0.162.

![Clock gain](reports/figures/clock_gain.png)

