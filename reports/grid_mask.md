## Grid and gap mask

1 s grid on `ts_local`, 01 Dec 20:00:42 UTC to 05 Dec 10:24:07 UTC: **311,006** points. A point is dropped if its feature window [t − 60 s, t] or label window [t, t + 30 s] touches a gap (known gaps plus connection seams on spot, perp-public and perp-market).

| | points | share |
|---|---|---|
| kept | 294,604 | 94.726% |
| dropped: feature window only | 360 | 0.116% |
| dropped: label window only | 150 | 0.048% |
| dropped: both windows | 566 | 0.182% |
| dropped: a row > 1 s late in the windows | 15,326 | 4.928% |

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
| 03 Dec 13:02:39 UTC | 44.5 s | seam | 104 | 74 |
| 03 Dec 13:02:41 UTC | 153.1 s | known | 213 | 183 |
| 03 Dec 13:03:12 UTC | 5.5 s | seam | 65 | 35 |
| 03 Dec 13:03:25 UTC | 4.7 s | seam | 64 | 34 |
| 03 Dec 13:03:32 UTC | 13.6 s | seam | 73 | 43 |
| 03 Dec 13:03:48 UTC | 8.5 s | seam | 68 | 38 |
| 03 Dec 13:04:12 UTC | 9.9 s | seam | 70 | 40 |
| 03 Dec 13:04:25 UTC | 27.0 s | seam | 87 | 57 |
| 03 Dec 13:04:57 UTC | 16.7 s | seam | 77 | 47 |
| 03 Dec 15:02:30 UTC | 14.0 s | run_change | 74 | 44 |
| 03 Dec 15:02:30 UTC | 12.6 s | run_change | 73 | 43 |
| 03 Dec 15:02:30 UTC | 12.5 s | known | 73 | 43 |
| 03 Dec 15:02:30 UTC | 12.6 s | run_change | 73 | 43 |
| 04 Dec 05:59:58 UTC | 1.8 s | seam | 62 | 32 |
