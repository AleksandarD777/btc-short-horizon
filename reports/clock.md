## Step 7: does the clock add to the baseline?

94,206 usable grid points, 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC, same walk-forward as the baseline (3 test folds, 30 s purge + 60 s embargo, everything fitted in-fold). Clock: one flag, 1 for the 60 s from each 5 min boundary (hourly and 15 min ones included), plus flag × spot_imbalance, perp_imbalance, spot_ofi_1s, perp_ofi_1s. Both ridges use the same rows; each has its own alpha, picked once on all test folds pooled (reports/alpha.md). Gain = R²_zero(ridge + clock) − R²_zero(ridge), in percentage points, with 95% bands resampling whole UTC hours. Diebold–Mariano: t on the squared-error difference, Newey–West lag 5 (label overlap) and 60 (whole window after a boundary); positive favours the clock. Where the two lags disagree, the hour-block band is the one to trust. Preliminary: rerun at freeze.

### y5 (θ = 1 bp; alpha 0.1 ridge, 0.1 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,200 | 0.0637 | 0.0629 | -0.08 [-0.47, +0.25] | -0.09 [-0.54, +0.23] | -0.62 (0.533) / -0.60 (0.551) | 0.255 → 0.254 | 0.692 → 0.695 |
|   after hourly | 840 | 0.1105 | 0.1229 | +1.24 [-0.50, +2.62] | +1.39 [-0.62, +3.24] | +1.97 (0.049) / +1.38 (0.168) | 0.317 → 0.317 | 0.722 → 0.736 |
|   after 15 min | 2,520 | 0.0665 | 0.0637 | -0.28 [-0.82, -0.03] | -0.30 [-0.94, -0.02] | -1.26 (0.209) / -1.49 (0.135) | 0.269 → 0.262 | 0.674 → 0.685 |
|   after 5 min | 6,840 | 0.0567 | 0.0553 | -0.14 [-0.61, +0.16] | -0.15 [-0.68, +0.13] | -0.83 (0.408) / -0.87 (0.387) | 0.238 → 0.240 | 0.695 → 0.693 |
| away | 40,801 | 0.0585 | 0.0580 | -0.05 [-0.09, +0.01] | -0.05 [-0.10, +0.02] | -2.04 (0.042) / -1.87 (0.062) | 0.242 → 0.241 | 0.674 → 0.674 |
| all | 51,001 | 0.0598 | 0.0592 | -0.06 [-0.15, +0.04] | -0.06 [-0.16, +0.03] | -1.46 (0.143) / -1.41 (0.159) | 0.244 → 0.243 | 0.678 → 0.678 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.09 [-1.40, +0.95] | +0.24 (0.809) / +0.21 (0.836) |
| 1 | 4,200 | -0.10 [-0.39, +0.01] | -0.64 (0.525) / -0.66 (0.509) |
| 2 | 1,680 | -0.28 [-3.34, +0.11] | -1.06 (0.291) / -1.06 (0.290) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.037 | -0.023 | -0.006 |
| flag × spot_imbalance | +0.016 | +0.041 | +0.031 |
| flag × perp_imbalance | +0.035 | +0.004 | +0.002 |
| flag × spot_ofi_1s | -0.007 | -0.002 | +0.020 |
| flag × perp_ofi_1s | +0.001 | +0.004 | -0.012 |

### y30 (θ = 2.5 bp; alpha 10000 ridge, 100000 + clock)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,193 | 0.0089 | 0.0091 | +0.02 [-0.24, +0.33] | +0.02 [-0.22, +0.34] | +0.21 (0.831) / +0.14 (0.885) | 0.101 → 0.110 | 0.576 → 0.580 |
|   after hourly | 840 | 0.0330 | 0.0406 | +0.76 [-1.06, +1.74] | +0.79 [-0.99, +1.88] | +1.81 (0.070) / +1.04 (0.298) | 0.135 → 0.135 | 0.559 → 0.576 |
|   after 15 min | 2,520 | 0.0129 | 0.0069 | -0.60 [-1.10, -0.09] | -0.61 [-1.07, -0.11] | -2.83 (0.005) / -2.15 (0.032) | 0.122 → 0.117 | 0.564 → 0.563 |
|   after 5 min | 6,833 | 0.0034 | 0.0049 | +0.15 [-0.09, +0.42] | +0.15 [-0.09, +0.42] | +1.11 (0.266) / +0.81 (0.416) | 0.080 → 0.095 | 0.583 → 0.588 |
| away | 40,783 | 0.0111 | 0.0097 | -0.14 [-0.49, +0.15] | -0.14 [-0.50, +0.14] | -1.43 (0.153) / -1.05 (0.295) | 0.107 → 0.099 | 0.576 → 0.573 |
| all | 50,976 | 0.0105 | 0.0095 | -0.10 [-0.35, +0.13] | -0.10 [-0.40, +0.13] | -1.27 (0.203) / -0.93 (0.352) | 0.105 → 0.096 | 0.576 → 0.574 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.51 [-0.19, +0.98] | +2.06 (0.039) / +1.14 (0.253) |
| 1 | 4,200 | -0.22 [-0.55, +0.01] | -1.53 (0.127) / -1.23 (0.219) |
| 2 | 1,673 | +0.12 [-1.17, +0.30] | +0.65 (0.517) / +0.59 (0.558) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.053 | -0.048 | +0.000 |
| flag × spot_imbalance | +0.074 | +0.081 | +0.067 |
| flag × perp_imbalance | +0.076 | +0.074 | +0.069 |
| flag × spot_ofi_1s | +0.001 | +0.001 | +0.002 |
| flag × perp_ofi_1s | +0.006 | +0.013 | +0.013 |

### Supporting: the flag and the size of moves, |y5|

Ridge forecast of |y5| (bp) from a volatility baseline: abs_ret_60s and trade_rate_60s (mean |1 s spot return| and spot trades per second, both over the last 60 s), against the same plus the flag. Same folds and in-fold fitting.

- Mean |y5|: 1.196 bp near boundaries, 1.025 bp away (test rows, before any baseline).
- RMSE: 1.3418 bp (volatility baseline) → 1.3406 bp (+ flag).
- MSE cut, all rows (n = 51,001): +0.18 [-0.02, +0.36] %, DM t lag 5 / 60 +2.14 (0.032) / +1.51 (0.131).
- MSE cut, near rows (n = 10,200): +1.05 [-0.55, +1.98] %, DM t lag 5 / 60 +3.58 (0.000) / +2.37 (0.018).
- Flag coefficient (bp of |y5| when the flag is on), per fold: fold 0: +0.158, fold 1: +0.148, fold 2: +0.162.
- Alpha: 0.1 (volatility baseline), 0.1 (+ flag).

### Sensitivity: one shared alpha at both ends of the range

The same alpha for both ridges, so only the clock terms differ. Gain in R²_zero percentage points, 95% bands resampling whole hours.

| target | alpha | near | after hourly | all |
|---|---|---|---|---|
| y5 | 1 | -0.08 [-0.49, +0.20] | +1.24 [-0.56, +2.64] | -0.06 [-0.15, +0.03] |
| y5 | 10000 | +0.12 [-0.26, +0.53] | +1.54 [-0.45, +3.20] | -0.04 [-0.16, +0.07] |
| y30 | 1 | -1.15 [-1.98, -0.18] | +1.54 [-3.07, +3.94] | -0.28 [-0.46, -0.07] |
| y30 | 10000 | -0.80 [-1.61, +0.09] | +1.53 [-2.94, +3.78] | -0.23 [-0.40, -0.03] |

![Clock gain](reports/figures/clock_gain.png)

