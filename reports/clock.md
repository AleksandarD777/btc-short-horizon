## Step 7: does the clock add to the baseline?

294,604 usable grid points, 01 Dec 20:01:42 UTC to 05 Dec 10:24:07 UTC, same walk-forward as the baseline (13 test folds, 30 s purge + 60 s embargo, everything fitted in-fold). Clock: one flag, 1 for the 60 s from each 5 min boundary (hourly and 15 min ones included), plus flag × spot_imbalance, perp_imbalance, spot_ofi_1s, perp_ofi_1s. Both ridges use the same rows; each has its own alpha, picked once on all test folds pooled (reports/alpha.md). Gain = R²_zero(ridge + clock) − R²_zero(ridge), in percentage points, with 95% bands resampling whole UTC hours. Diebold–Mariano: t on the squared-error difference, Newey–West lag 5; positive favours the clock. Lag 5 covers the y5 label overlap (4 s) but not y30's (29 s), so the y30 DM column is indicative only. Errors also cluster within the minute after a boundary, which neither lag covers, so the hour-block band is the one to trust.

### y5 (θ = 1 bp; alpha 1000 ridge, 1000 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p) | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 49,593 | 0.0109 | 0.0110 | +0.01 [-0.01, +0.04] | +0.01 [-0.02, +0.04] | +1.10 (0.270) | 0.103 → 0.104 | 0.576 → 0.576 |
|   after hourly | 3,715 | 0.0161 | 0.0163 | +0.02 [-0.07, +0.15] | +0.02 [-0.08, +0.15] | +0.54 (0.589) | 0.130 → 0.130 | 0.579 → 0.583 |
|   after 15 min | 12,311 | 0.0088 | 0.0087 | -0.01 [-0.06, +0.03] | -0.01 [-0.06, +0.03] | -0.51 (0.607) | 0.094 → 0.093 | 0.571 → 0.570 |
|   after 5 min | 33,567 | 0.0110 | 0.0112 | +0.02 [-0.02, +0.06] | +0.02 [-0.02, +0.06] | +1.50 (0.133) | 0.104 → 0.105 | 0.578 → 0.578 |
| away | 202,217 | 0.0132 | 0.0132 | -0.00 [-0.01, -0.00] | -0.00 [-0.01, -0.00] | -2.29 (0.022) | 0.115 → 0.115 | 0.576 → 0.576 |
| all | 251,810 | 0.0127 | 0.0127 | -0.00 [-0.01, +0.01] | -0.00 [-0.01, +0.01] | -0.01 (0.993) | 0.112 → 0.112 | 0.576 → 0.576 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p) |
|---|---|---|---|
| 0 | 4,260 | +0.35 [-1.01, +1.16] | +0.95 (0.342) |
| 1 | 4,101 | -0.16 [-0.48, +0.01] | -0.82 (0.411) |
| 2 | 4,260 | -0.34 [-1.08, +0.11] | -1.77 (0.076) |
| 3 | 3,989 | +0.06 [-0.00, +0.19] | +0.96 (0.339) |
| 4 | 3,289 | -0.01 [-0.09, +0.05] | -0.16 (0.869) |
| 5 | 3,987 | +0.04 [-0.03, +0.11] | +1.31 (0.191) |
| 6 | 3,959 | -0.02 [-0.11, +0.06] | -0.34 (0.736) |
| 7 | 4,200 | +0.09 [-0.03, +0.20] | +1.77 (0.077) |
| 8 | 4,006 | -0.12 [-0.21, +0.01] | -1.96 (0.050) |
| 9 | 3,936 | +0.06 [-0.03, +0.12] | +1.67 (0.094) |
| 10 | 3,606 | +0.01 [-0.03, +0.04] | +0.69 (0.490) |
| 11 | 4,320 | +0.03 [-0.05, +0.07] | +0.79 (0.430) |
| 12 | 1,680 | +0.15 [-0.02, +0.36] | +1.50 (0.133) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 | fold 3 | fold 4 | fold 5 | fold 6 | fold 7 | fold 8 | fold 9 | fold 10 | fold 11 | fold 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flag | -0.038 | -0.026 | -0.014 | -0.009 | -0.009 | -0.013 | -0.012 | +0.002 | +0.001 | -0.005 | -0.007 | -0.010 | -0.012 |
| flag × spot_imbalance | +0.018 | +0.035 | +0.022 | +0.026 | +0.013 | +0.006 | +0.006 | +0.003 | +0.012 | +0.012 | +0.023 | +0.029 | +0.027 |
| flag × perp_imbalance | +0.035 | +0.011 | +0.013 | +0.004 | +0.012 | +0.011 | +0.005 | +0.002 | +0.004 | +0.003 | -0.006 | -0.008 | -0.009 |
| flag × spot_ofi_1s | -0.011 | -0.005 | +0.006 | +0.004 | +0.005 | -0.003 | -0.034 | -0.040 | -0.038 | -0.003 | +0.000 | +0.013 | +0.023 |
| flag × perp_ofi_1s | +0.000 | +0.005 | -0.007 | -0.006 | -0.000 | +0.008 | +0.033 | +0.044 | +0.048 | +0.027 | +0.025 | +0.016 | +0.010 |

### y30 (θ = 2.5 bp; alpha 10000 ridge, 10000 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p) | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 49,593 | 0.0050 | 0.0048 | -0.02 [-0.10, +0.05] | -0.02 [-0.10, +0.05] | -0.86 (0.389) | 0.061 → 0.059 | 0.543 → 0.543 |
|   after hourly | 3,715 | 0.0117 | 0.0113 | -0.04 [-0.28, +0.27] | -0.05 [-0.29, +0.28] | -0.51 (0.612) | 0.132 → 0.123 | 0.535 → 0.533 |
|   after 15 min | 12,311 | 0.0023 | 0.0020 | -0.03 [-0.21, +0.11] | -0.03 [-0.20, +0.11] | -0.77 (0.440) | 0.038 → 0.037 | 0.540 → 0.536 |
|   after 5 min | 33,567 | 0.0053 | 0.0051 | -0.01 [-0.12, +0.08] | -0.01 [-0.12, +0.08] | -0.42 (0.673) | 0.063 → 0.061 | 0.544 → 0.546 |
| away | 202,192 | 0.0045 | 0.0045 | -0.00 [-0.01, +0.01] | -0.00 [-0.01, +0.01] | -0.69 (0.492) | 0.062 → 0.062 | 0.537 → 0.537 |
| all | 251,785 | 0.0046 | 0.0046 | -0.01 [-0.02, +0.01] | -0.01 [-0.02, +0.01] | -1.08 (0.282) | 0.062 → 0.061 | 0.538 → 0.538 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p) |
|---|---|---|---|
| 0 | 4,260 | +1.27 [-0.75, +2.49] | +1.66 (0.096) |
| 1 | 4,101 | -2.01 [-2.81, -1.53] | -4.67 (0.000) |
| 2 | 4,260 | -0.58 [-1.67, +0.05] | -1.68 (0.093) |
| 3 | 3,989 | +0.02 [-0.23, +0.15] | +0.18 (0.854) |
| 4 | 3,289 | -0.12 [-0.38, +0.06] | -1.53 (0.125) |
| 5 | 3,987 | -0.08 [-0.35, +0.15] | -1.15 (0.249) |
| 6 | 3,959 | -0.01 [-0.13, +0.16] | -0.09 (0.926) |
| 7 | 4,200 | +0.04 [-0.05, +0.14] | +0.88 (0.380) |
| 8 | 4,006 | +0.03 [-0.13, +0.22] | +0.64 (0.520) |
| 9 | 3,936 | +0.12 [-0.14, +0.34] | +1.52 (0.128) |
| 10 | 3,606 | +0.05 [-0.05, +0.22] | +1.41 (0.157) |
| 11 | 4,320 | -0.09 [-0.42, +0.08] | -1.14 (0.254) |
| 12 | 1,680 | +0.20 [-0.73, +0.68] | +1.23 (0.217) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 | fold 3 | fold 4 | fold 5 | fold 6 | fold 7 | fold 8 | fold 9 | fold 10 | fold 11 | fold 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flag | -0.144 | -0.125 | -0.039 | +0.005 | +0.013 | -0.033 | -0.036 | -0.018 | -0.019 | -0.044 | -0.044 | -0.081 | -0.072 |
| flag × spot_imbalance | +0.110 | +0.107 | +0.068 | +0.080 | +0.076 | +0.033 | +0.040 | +0.043 | +0.053 | +0.068 | +0.072 | +0.095 | +0.090 |
| flag × perp_imbalance | +0.149 | +0.114 | +0.095 | +0.075 | +0.060 | +0.065 | +0.049 | +0.054 | +0.066 | +0.051 | +0.047 | +0.018 | +0.031 |
| flag × spot_ofi_1s | -0.037 | -0.039 | -0.024 | -0.013 | +0.028 | +0.079 | +0.013 | -0.015 | -0.016 | +0.016 | +0.014 | -0.013 | +0.020 |
| flag × perp_ofi_1s | -0.014 | +0.006 | +0.010 | +0.001 | -0.044 | -0.087 | -0.068 | -0.041 | -0.032 | -0.048 | -0.043 | -0.017 | -0.033 |

### Supporting: the flag and the size of moves, |y5|

Ridge forecast of |y5| (bp) from a volatility baseline: abs_ret_60s and trade_rate_60s (mean |1 s spot return| and spot trades per second, both over the last 60 s), against the same plus the flag. Same folds and in-fold fitting.

- Mean |y5|: 3.430 bp near boundaries, 3.229 bp away (test rows, before any baseline).
- RMSE: 3.4071 bp (volatility baseline) → 3.4064 bp (+ flag).
- MSE cut, all rows (n = 251,810): +0.04 [+0.01, +0.07] %, DM t +3.22 (0.001).
- MSE cut, near rows (n = 49,593): +0.45 [+0.32, +0.58] %, DM t +8.28 (0.000).
- Flag coefficient (bp of |y5| when the flag is on), per fold: fold 0: +0.160, fold 1: +0.142, fold 2: +0.139, fold 3: +0.120, fold 4: +0.124, fold 5: +0.134, fold 6: +0.133, fold 7: +0.130, fold 8: +0.153, fold 9: +0.174, fold 10: +0.163, fold 11: +0.181, fold 12: +0.175.
- Alpha: 0.1 (volatility baseline), 0.1 (+ flag).

### Sensitivity: one shared alpha at both ends of the range

The same alpha for both ridges, so only the clock terms differ. Gain in R²_zero percentage points, 95% bands resampling whole hours.

| target | alpha | near | after hourly | all |
|---|---|---|---|---|
| y5 | 1 | +0.01 [-0.02, +0.04] | +0.02 [-0.08, +0.13] | -0.00 [-0.01, +0.01] |
| y5 | 10000 | +0.03 [-0.00, +0.06] | +0.03 [-0.09, +0.16] | +0.00 [-0.01, +0.01] |
| y30 | 1 | -0.04 [-0.14, +0.05] | -0.05 [-0.32, +0.30] | -0.01 [-0.03, +0.01] |
| y30 | 10000 | -0.02 [-0.10, +0.06] | -0.04 [-0.31, +0.26] | -0.01 [-0.02, +0.01] |

![Clock gain](reports/figures/clock_gain.png)

The gain in each 10 s bin of seconds since the last 5 min boundary; the flag is on in the first 60 s:

![Clock gain by second](reports/figures/clock_by_second.png)

