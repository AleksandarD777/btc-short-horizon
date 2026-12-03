## Grid and gap mask

1 s grid on `ts_local`, 01 Dec 20:00:42 UTC to 02 Dec 22:21:22 UTC: **94,841** points. A point is dropped if its feature window [t − 60 s, t] or label window [t, t + 30 s] touches a gap (known gaps plus connection seams on spot, perp-public and perp-market).

| | points | share |
|---|---|---|
| kept | 93,145 | 98.212% |
| dropped: feature window only | 180 | 0.190% |
| dropped: label window only | 60 | 0.063% |
| dropped: both windows | 395 | 0.416% |
| dropped: a row > 1 s late in the windows | 1,061 | 1.119% |

Late delivery: a row of spot aggTrade, perp bookTicker or perp aggTrade arrived > 1 s after its exchange time inside [t − feature window, t + label window]. Those features were stale when we had them; shifting them back to exchange time would be lookahead, so the point is dropped. Of the kept points:

- y5 NaN (no mid at t+5 s: end of data or cutoff): 5
- y30 NaN (no mid at t+30 s: end of data or cutoff): 30

Points touched, per gap (a point can touch several):

| gap start (UTC) | length | type | feature | label |
|---|---|---|---|---|
| 01 Dec 20:00:31 UTC | 10.8 s | known | 60 | 0 |
| 02 Dec 14:02:29 UTC | 13.0 s | run_change | 73 | 43 |
| 02 Dec 14:02:30 UTC | 12.1 s | known | 72 | 42 |
| 02 Dec 14:02:30 UTC | 11.9 s | run_change | 72 | 42 |
| 02 Dec 14:02:30 UTC | 11.9 s | run_change | 72 | 42 |
| 02 Dec 15:09:04 UTC | 381.9 s | known | 442 | 412 |
| 02 Dec 15:15:24 UTC | 2.0 s | seam | 62 | 32 |
| 02 Dec 15:15:24 UTC | 1.9 s | seam | 62 | 32 |
