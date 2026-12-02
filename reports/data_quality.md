## Data quality

Continuous capture from **01 Dec 20:00:41 UTC** to **02 Dec 16:51:24 UTC** (holdout cutoff 05 Dec 10:24:08 UTC; nothing after it is read). **20.8 h** elapsed, **20.7 h** captured, uptime **99.493%** (380.3 s in gaps).

### Gaps

| start (UTC) | length | type | what |
|---|---|---|---|
| 02 Dec 14:02:29.168 | 13.0 s | run_change | um_market: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 14:02:30.117 | 12.1 s | known | planned restart (deploy at HH:02:30); 10 s close_timeout on shutdown |
| 02 Dec 14:02:30.135 | 11.9 s | run_change | um_public: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 14:02:30.150 | 11.9 s | run_change | spot: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 15:09:19.105 | 367.2 s | known | Shared VPS: another user's job ran out of memory (10.7 GB of 12 GB, no swap) and the machi |
| 02 Dec 15:15:24.027 | 2.0 s | seam | spot: run 1796220161240422 conn 1 -> run 1796220161240422 conn 2 |
| 02 Dec 15:15:24.449 | 1.9 s | seam | um_public: run 1796220161240422 conn 1 -> run 1796220161240422 conn 2 |

Type *known* comes from `config/known_gaps.toml`; *seam* and *run_change* are found in the data (last row of one connection to the first row of the next). Cross-check of the known gaps against the data:

- known gap at 01 Dec 20:00:31 UTC: ends at the continuous-capture start
- known gap at 02 Dec 14:02:30 UTC: matches run_change
- known gap at 02 Dec 15:09:19 UTC: matches seam

### Messages per second

| stream | rows | mean msg/s | lowest hour | highest hour |
|---|---|---|---|---|
| binance_spot/bookTicker | 14,187,257 | 189.06 | 106.20 | 356.93 |
| binance_spot/aggTrade | 819,316 | 10.92 | 6.03 | 25.76 |
| binance_spot/depth | 744,937 | 9.93 | 9.03 | 10.00 |
| binance_spot/depth_snapshot | 127 | 0.00 | 0.00 | 0.00 |
| binance_um/bookTicker | 41,708,612 | 555.80 | 309.72 | 1219.09 |
| binance_um/aggTrade | 1,414,205 | 18.85 | 9.20 | 50.02 |
| binance_um/depth | 731,829 | 9.75 | 8.82 | 9.80 |
| binance_um/depth_snapshot | 127 | 0.00 | 0.00 | 0.00 |
| binance_um/markPrice | 75,031 | 1.00 | 1.00 | 1.00 |
| binance_um/forceOrder | 993 | 0.01 | 0.00 | 0.03 |

![Message rates](reports/figures/message_rates.png)

### Latency (ts_local − ts_exchange)

`ts_exchange` is Binance's event time `E` (when it pushed the message). Spot bookTicker has no `E`, so spot latency is measured on aggTrade; perp on bookTicker. Rows inside known gaps are left out (the 2 Dec freeze stamped a backlog up to 365 s late).

| | messages | p50 | p90 | p99 | p99.9 | max bin | left out |
|---|---|---|---|---|---|---|---|
| spot (aggTrade, E) | 818,851 | 117.4 ms | 140.0 ms | 385.2 ms | 479.7 ms | 3,912 ms | 465 |
| perp (bookTicker, E) | 41,695,592 | 121.7 ms | 142.1 ms | 403.4 ms | 1,547 ms | > 5000 ms | 13,020 |

![Latency](reports/figures/latency_cdf.png)

**Late-delivery episodes** (latency > 1000 ms outside known gaps, late rows < 5 s apart grouped). The collector's loop lag stayed normal in these, so the delay was upstream (network or Binance). Late `ts_local` cannot leak future data, but features built then are stale.

| stream | start (UTC) | length | late rows | max latency |
|---|---|---|---|---|
| spot (aggTrade, E) | 02 Dec 11:56:03 | 1 s | 130 | 3,912 ms |
| spot (aggTrade, E) | 02 Dec 15:09:04 | 13 s | 150 | 2,496 ms |
| spot (aggTrade, E) | 2 more short episode(s), < 100 rows | | | |
| perp (bookTicker, E) | 01 Dec 21:05:02 | 3 s | 9,110 | 1,416 ms |
| perp (bookTicker, E) | 01 Dec 22:37:04 | 12 s | 44,937 | 1,531 ms |
| perp (bookTicker, E) | 01 Dec 23:06:22 | 2 s | 1,791 | 2,974 ms |
| perp (bookTicker, E) | 01 Dec 23:06:41 | 20 s | 19,066 | 7,164 ms |
| perp (bookTicker, E) | 02 Dec 08:00:45 | 8 s | 23,703 | 1,645 ms |
| perp (bookTicker, E) | 02 Dec 11:56:03 | 18 s | 18,805 | 8,370 ms |
| perp (bookTicker, E) | 02 Dec 11:58:17 | 0 s | 256 | 1,447 ms |
| perp (bookTicker, E) | 02 Dec 14:30:03 | 11 s | 30,873 | 1,331 ms |
| perp (bookTicker, E) | 02 Dec 14:30:21 | 4 s | 10,099 | 1,216 ms |
| perp (bookTicker, E) | 02 Dec 15:09:04 | 15 s | 8,224 | 3,928 ms |
| perp (bookTicker, E) | 02 Dec 16:50:50 | 5 s | 10,803 | 1,435 ms |
| perp (bookTicker, E) | 1 more short episode(s), < 100 rows | | | |

### Collector lag

From `events.jsonl`. Loop lag is how late a 100 ms sleep wakes up; it bounds how late `ts_local` can be stamped. Per-flush lag is logged since the 2 Dec 14:02 restart.

| | samples | median | p99 | max |
|---|---|---|---|---|
| event-loop lag, max per minute | 1,244 | 30.9 ms | 95.7 ms | 365,054 ms |
| event-loop lag, p99 per minute | 1,244 | 11.3 ms | 26.4 ms | 3,159 ms |
| loop lag during a flush (max) | 160 | 27.0 ms | 116.9 ms | 635.2 ms |
| flush duration | 1,235 | 393.1 ms | 1,175 ms | 1,841 ms |

The 365 s maximum is the 2 Dec freeze (see Incident). ![Loop lag](reports/figures/loop_lag.png)

### Duplicates and anomalies

A duplicate is an ID seen again (bookTicker `update_id`, aggTrade `agg_id`, depth `(U, u)`), split into identical resends and repeats with changed content. Crossed means bid ≥ ask (includes zero spread). Nothing is dropped at collection.

| stream | duplicate, identical | duplicate, changed | crossed | zero spread |
|---|---|---|---|---|
| binance_spot/bookTicker | 0 | 0 | 0 | 0 |
| binance_spot/aggTrade | 0 | 0 | - | - |
| binance_spot/depth | 0 | 0 | - | - |
| binance_um/bookTicker | 0 | 0 | 0 | 0 |
| binance_um/aggTrade | 0 | 0 | - | - |
| binance_um/depth | 0 | 0 | - | - |

### Depth: resyncs and book_valid

Offline sync check, no level book: a book is valid once a REST snapshot is bridged by a diff and stays valid while every diff links to the previous one (spot `U = prev u + 1`, perp `pu = prev u`).

| venue | connections | syncs | chain breaks | book_valid coverage |
|---|---|---|---|---|
| binance_spot | 3 | 3 | 0 | 99.493% |
| binance_um | 3 | 3 | 0 | 99.491% |

### Incident: 2 Dec, machine froze for 6 minutes

Shared VPS, another user's job ran out of memory, machine froze for 6 minutes (15:09:19–15:15:26 UTC). The collector survived but recorded nothing in that window; messages queued meanwhile were read in a burst with `ts_local` up to 365 s late. Those rows lie inside the known gap and are excluded from latency statistics and masked out of the grid. Delivery was already late (up to 3.9 s) from 15:09:04, 15 s before the gap. Spot and perp-public reconnected; depth resynced from fresh snapshots. Details: `notes/incidents.md`.

