## Data quality

Continuous capture from **01 Dec 20:00:41 UTC** to **05 Dec 10:24:08 UTC** (holdout cutoff 05 Dec 10:24:08 UTC; nothing after it is read). **86.4 h** elapsed, **86.2 h** captured, uptime **99.818%** (565.7 s in gaps).

### Gaps

| start (UTC) | length | type | what |
|---|---|---|---|
| 02 Dec 14:02:29.168 | 13.0 s | run_change | um_market: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 14:02:30.117 | 12.1 s | known | planned restart (deploy at HH:02:30); 10 s close_timeout on shutdown |
| 02 Dec 14:02:30.135 | 11.9 s | run_change | um_public: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 14:02:30.150 | 11.9 s | run_change | spot: run 1796155240829954 conn 1 -> run 1796220161240422 conn 1 |
| 02 Dec 15:09:04.436 | 381.9 s | known | Shared VPS: another user's job ran out of memory (10.7 GB of 12 GB, no swap) and the machi |
| 02 Dec 15:15:24.027 | 2.0 s | seam | spot: run 1796220161240422 conn 1 -> run 1796220161240422 conn 2 |
| 02 Dec 15:15:24.449 | 1.9 s | seam | um_public: run 1796220161240422 conn 1 -> run 1796220161240422 conn 2 |
| 03 Dec 13:02:39.167 | 44.5 s | seam | um_market: run 1796220161240422 conn 1 -> run 1796220161240422 conn 2 |
| 03 Dec 13:02:41.071 | 153.1 s | known | Network stall: rows on every stream (spot and perp) were over 1 s late from 13:02:41.071,  |
| 03 Dec 13:03:12.099 | 5.5 s | seam | um_public: run 1796220161240422 conn 2 -> run 1796220161240422 conn 3 |
| 03 Dec 13:03:25.072 | 4.7 s | seam | um_public: run 1796220161240422 conn 3 -> run 1796220161240422 conn 4 |
| 03 Dec 13:03:32.101 | 13.6 s | seam | spot: run 1796220161240422 conn 2 -> run 1796220161240422 conn 3 |
| 03 Dec 13:03:48.269 | 8.5 s | seam | um_public: run 1796220161240422 conn 4 -> run 1796220161240422 conn 5 |
| 03 Dec 13:04:12.465 | 9.9 s | seam | um_public: run 1796220161240422 conn 5 -> run 1796220161240422 conn 6 |
| 03 Dec 13:04:25.542 | 27.0 s | seam | spot: run 1796220161240422 conn 3 -> run 1796220161240422 conn 5 |
| 03 Dec 13:04:57.453 | 16.7 s | seam | um_public: run 1796220161240422 conn 6 -> run 1796220161240422 conn 7 |
| 03 Dec 15:02:30.207 | 14.0 s | run_change | um_market: run 1796220161240422 conn 2 -> run 1796310162398874 conn 1 |
| 03 Dec 15:02:30.667 | 12.6 s | run_change | spot: run 1796220161240422 conn 5 -> run 1796310162398874 conn 1 |
| 03 Dec 15:02:30.675 | 12.5 s | known | planned restart (deploy at HH:02:30). The stopping process still had the 10 s close_timeou |
| 03 Dec 15:02:30.675 | 12.6 s | run_change | um_public: run 1796220161240422 conn 7 -> run 1796310162398874 conn 1 |
| 04 Dec 05:59:58.636 | 1.8 s | seam | um_public: run 1796310162398874 conn 1 -> run 1796310162398874 conn 2 |

Type *known* comes from `config/known_gaps.toml`; *seam* and *run_change* are found in the data (last row of one connection to the first row of the next). Cross-check of the known gaps against the data:

- known gap at 01 Dec 20:00:31 UTC: ends at the continuous-capture start
- known gap at 02 Dec 14:02:30 UTC: matches run_change
- known gap at 02 Dec 15:09:04 UTC: matches seam
- known gap at 03 Dec 13:02:41 UTC: matches seam
- known gap at 03 Dec 15:02:30 UTC: matches run_change

### Messages per second

| stream | rows | mean msg/s | lowest hour | highest hour |
|---|---|---|---|---|
| binance_spot/bookTicker | 124,640,237 | 400.76 | 104.23 | 875.52 |
| binance_spot/aggTrade | 12,112,830 | 38.95 | 6.03 | 163.17 |
| binance_spot/depth | 3,102,545 | 9.98 | 9.03 | 10.00 |
| binance_spot/depth_snapshot | 522 | 0.00 | 0.00 | 0.00 |
| binance_um/bookTicker | 334,514,895 | 1075.59 | 309.72 | 2320.42 |
| binance_um/aggTrade | 28,739,320 | 92.41 | 9.20 | 610.25 |
| binance_um/depth | 3,043,384 | 9.79 | 8.82 | 9.80 |
| binance_um/depth_snapshot | 526 | 0.00 | 0.00 | 0.00 |
| binance_um/markPrice | 310,938 | 1.00 | 0.99 | 1.00 |
| binance_um/forceOrder | 15,931 | 0.05 | 0.00 | 0.20 |

![Message rates](reports/figures/message_rates.png)

### Latency (ts_local − ts_exchange)

`ts_exchange` is Binance's event time `E` (when it pushed the message). Spot bookTicker has no `E`, so spot latency is measured on aggTrade; perp on bookTicker. Rows inside known gaps are left out (the 2 Dec freeze stamped a backlog up to 365 s late).

| | messages | p50 | p90 | p99 | p99.9 | max bin | left out |
|---|---|---|---|---|---|---|---|
| spot (aggTrade, E) | 12,105,036 | 113.9 ms | 130.7 ms | 358.8 ms | 459.1 ms | > 5000 ms | 7,794 |
| perp (bookTicker, E) | 334,433,517 | 119.2 ms | 173.2 ms | > 5000 ms | > 5000 ms | > 5000 ms | 81,378 |

![Latency](reports/figures/latency_cdf.png)

**Late-delivery episodes** (latency > 1000 ms outside known gaps, late rows < 5 s apart grouped). The collector's loop lag stayed normal in these, so the delay was upstream (network or Binance). Late `ts_local` cannot leak future data, but features built then are stale.

| stream | start (UTC) | length | late rows | max latency |
|---|---|---|---|---|
| spot (aggTrade, E) | 02 Dec 11:56:03 | 1 s | 130 | 3,912 ms |
| spot (aggTrade, E) | 03 Dec 10:45:41 | 2 s | 210 | 2,443 ms |
| spot (aggTrade, E) | 03 Dec 14:34:39 | 4 s | 870 | 1,673 ms |
| spot (aggTrade, E) | 04 Dec 05:42:26 | 14 s | 256 | 6,483 ms |
| spot (aggTrade, E) | 04 Dec 05:59:30 | 26 s | 794 | 13,777 ms |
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
| perp (bookTicker, E) | 02 Dec 16:50:50 | 5 s | 10,803 | 1,435 ms |
| perp (bookTicker, E) | 02 Dec 17:08:25 | 0 s | 599 | 1,015 ms |
| perp (bookTicker, E) | 02 Dec 21:45:19 | 19 s | 60,275 | 2,767 ms |
| perp (bookTicker, E) | 02 Dec 23:21:41 | 5 s | 12,204 | 1,540 ms |
| perp (bookTicker, E) | 02 Dec 23:22:11 | 11 s | 33,629 | 2,161 ms |
| perp (bookTicker, E) | 03 Dec 05:20:58 | 28 s | 105,838 | 3,745 ms |
| perp (bookTicker, E) | 03 Dec 05:25:19 | 9 s | 34,764 | 1,471 ms |
| perp (bookTicker, E) | 03 Dec 05:29:21 | 37 s | 128,573 | 5,264 ms |
| perp (bookTicker, E) | 03 Dec 05:30:04 | 5 s | 14,239 | 1,269 ms |
| perp (bookTicker, E) | 03 Dec 05:50:20 | 32 s | 83,659 | 3,825 ms |
| perp (bookTicker, E) | 03 Dec 05:51:02 | 23 s | 69,225 | 2,988 ms |
| perp (bookTicker, E) | 03 Dec 06:00:13 | 2 s | 6,260 | 1,159 ms |
| perp (bookTicker, E) | 03 Dec 06:00:22 | 7 s | 12,026 | 1,105 ms |
| perp (bookTicker, E) | 03 Dec 06:07:19 | 8 s | 22,820 | 1,225 ms |
| perp (bookTicker, E) | 03 Dec 06:09:31 | 11 s | 32,876 | 2,111 ms |
| perp (bookTicker, E) | 03 Dec 06:17:43 | 13 s | 32,607 | 2,633 ms |
| perp (bookTicker, E) | 03 Dec 06:21:36 | 2 s | 6,136 | 1,103 ms |
| perp (bookTicker, E) | 03 Dec 07:22:11 | 5 s | 23,833 | 1,405 ms |
| perp (bookTicker, E) | 03 Dec 07:34:12 | 5 s | 19,472 | 1,272 ms |
| perp (bookTicker, E) | 03 Dec 09:00:02 | 1 s | 3,841 | 1,119 ms |
| perp (bookTicker, E) | 03 Dec 09:04:37 | 9 s | 35,800 | 1,871 ms |
| perp (bookTicker, E) | 03 Dec 09:05:22 | 6 s | 22,749 | 1,537 ms |
| perp (bookTicker, E) | 03 Dec 09:24:12 | 3 s | 10,710 | 1,139 ms |
| perp (bookTicker, E) | 03 Dec 09:24:25 | 3 s | 13,582 | 1,326 ms |
| perp (bookTicker, E) | 03 Dec 09:37:38 | 63 s | 229,907 | 5,626 ms |
| perp (bookTicker, E) | 03 Dec 09:39:12 | 279 s | 862,792 | 25,968 ms |
| perp (bookTicker, E) | 03 Dec 09:45:02 | 18 s | 73,410 | 2,121 ms |
| perp (bookTicker, E) | 03 Dec 09:49:30 | 8 s | 24,276 | 1,705 ms |
| perp (bookTicker, E) | 03 Dec 09:51:14 | 2 s | 8,007 | 1,148 ms |
| perp (bookTicker, E) | 03 Dec 09:51:44 | 853 s | 2,474,287 | 48,498 ms |
| perp (bookTicker, E) | 03 Dec 10:12:04 | 1 s | 2,657 | 1,055 ms |
| perp (bookTicker, E) | 03 Dec 10:40:04 | 4 s | 11,062 | 1,483 ms |
| perp (bookTicker, E) | 03 Dec 10:45:41 | 1 s | 3,393 | 2,628 ms |
| perp (bookTicker, E) | 03 Dec 12:09:00 | 715 s | 1,976,607 | 31,271 ms |
| perp (bookTicker, E) | 03 Dec 12:28:15 | 3 s | 10,483 | 1,232 ms |
| perp (bookTicker, E) | 03 Dec 12:53:23 | 7 s | 21,248 | 1,784 ms |
| perp (bookTicker, E) | 03 Dec 12:55:12 | 3 s | 12,407 | 1,271 ms |
| perp (bookTicker, E) | 03 Dec 13:00:15 | 2 s | 7,461 | 1,130 ms |
| perp (bookTicker, E) | 03 Dec 13:45:12 | 13 s | 53,210 | 1,530 ms |
| perp (bookTicker, E) | 03 Dec 13:48:14 | 12 s | 58,468 | 1,809 ms |
| perp (bookTicker, E) | 03 Dec 14:30:02 | 102 s | 281,780 | 7,151 ms |
| perp (bookTicker, E) | 03 Dec 14:46:05 | 20 s | 64,731 | 1,836 ms |
| perp (bookTicker, E) | 03 Dec 15:00:02 | 17 s | 46,906 | 1,939 ms |
| perp (bookTicker, E) | 03 Dec 15:04:20 | 18 s | 39,956 | 3,074 ms |
| perp (bookTicker, E) | 03 Dec 15:17:15 | 8 s | 17,446 | 1,468 ms |
| perp (bookTicker, E) | 03 Dec 15:18:16 | 7 s | 10,562 | 1,141 ms |
| perp (bookTicker, E) | 03 Dec 15:18:34 | 0 s | 106 | 1,005 ms |
| perp (bookTicker, E) | 03 Dec 15:19:03 | 10 s | 19,226 | 1,290 ms |
| perp (bookTicker, E) | 03 Dec 15:19:22 | 3 s | 2,330 | 1,026 ms |
| perp (bookTicker, E) | 03 Dec 15:21:04 | 31 s | 81,860 | 2,806 ms |
| perp (bookTicker, E) | 03 Dec 15:33:06 | 30 s | 76,744 | 2,137 ms |
| perp (bookTicker, E) | 03 Dec 16:01:22 | 7 s | 19,807 | 1,219 ms |
| perp (bookTicker, E) | 03 Dec 16:02:24 | 0 s | 292 | 1,007 ms |
| perp (bookTicker, E) | 03 Dec 16:18:09 | 5 s | 21,387 | 1,349 ms |
| perp (bookTicker, E) | 03 Dec 17:04:20 | 2 s | 8,535 | 1,175 ms |
| perp (bookTicker, E) | 03 Dec 18:11:03 | 3 s | 11,402 | 1,253 ms |
| perp (bookTicker, E) | 03 Dec 18:37:54 | 1 s | 2,764 | 1,056 ms |
| perp (bookTicker, E) | 03 Dec 20:10:29 | 149 s | 397,392 | 13,915 ms |
| perp (bookTicker, E) | 03 Dec 20:15:05 | 29 s | 92,959 | 2,366 ms |
| perp (bookTicker, E) | 03 Dec 20:46:26 | 2 s | 8,453 | 1,188 ms |
| perp (bookTicker, E) | 03 Dec 20:55:03 | 1 s | 3,215 | 1,064 ms |
| perp (bookTicker, E) | 03 Dec 21:00:31 | 8 s | 19,544 | 1,365 ms |
| perp (bookTicker, E) | 03 Dec 21:20:05 | 52 s | 146,060 | 6,419 ms |
| perp (bookTicker, E) | 03 Dec 21:21:05 | 9 s | 25,763 | 1,395 ms |
| perp (bookTicker, E) | 03 Dec 21:21:20 | 22 s | 57,991 | 2,029 ms |
| perp (bookTicker, E) | 03 Dec 21:23:02 | 41 s | 109,130 | 5,359 ms |
| perp (bookTicker, E) | 03 Dec 21:24:15 | 36 s | 98,168 | 5,009 ms |
| perp (bookTicker, E) | 03 Dec 21:25:11 | 2 s | 6,230 | 1,148 ms |
| perp (bookTicker, E) | 03 Dec 23:18:05 | 2 s | 6,857 | 1,228 ms |
| perp (bookTicker, E) | 04 Dec 00:27:52 | 2 s | 5,422 | 1,226 ms |
| perp (bookTicker, E) | 04 Dec 01:33:46 | 3 s | 7,640 | 1,127 ms |
| perp (bookTicker, E) | 04 Dec 02:12:00 | 6 s | 11,795 | 1,469 ms |
| perp (bookTicker, E) | 04 Dec 05:03:21 | 0 s | 894 | 1,020 ms |
| perp (bookTicker, E) | 04 Dec 05:42:27 | 14 s | 7,007 | 2,628 ms |
| perp (bookTicker, E) | 04 Dec 05:59:29 | 30 s | 32,258 | 19,507 ms |
| perp (bookTicker, E) | 04 Dec 07:50:11 | 10 s | 31,652 | 1,847 ms |
| perp (bookTicker, E) | 04 Dec 07:50:32 | 1 s | 1,135 | 1,024 ms |
| perp (bookTicker, E) | 04 Dec 08:33:20 | 20 s | 59,806 | 2,828 ms |
| perp (bookTicker, E) | 04 Dec 09:00:03 | 12 s | 33,740 | 1,687 ms |
| perp (bookTicker, E) | 04 Dec 10:20:11 | 6 s | 14,988 | 1,466 ms |
| perp (bookTicker, E) | 04 Dec 10:26:15 | 13 s | 41,394 | 2,265 ms |
| perp (bookTicker, E) | 04 Dec 12:05:04 | 1 s | 1,392 | 1,159 ms |
| perp (bookTicker, E) | 04 Dec 12:23:01 | 1 s | 4,117 | 1,169 ms |
| perp (bookTicker, E) | 04 Dec 13:28:28 | 8 s | 23,027 | 1,903 ms |
| perp (bookTicker, E) | 04 Dec 13:30:00 | 169 s | 406,931 | 19,429 ms |
| perp (bookTicker, E) | 04 Dec 13:58:57 | 165 s | 449,765 | 8,317 ms |
| perp (bookTicker, E) | 04 Dec 14:30:03 | 5 s | 11,267 | 1,398 ms |
| perp (bookTicker, E) | 04 Dec 14:45:11 | 0 s | 1,810 | 1,019 ms |
| perp (bookTicker, E) | 04 Dec 15:00:03 | 11 s | 27,476 | 1,570 ms |
| perp (bookTicker, E) | 04 Dec 15:07:47 | 25 s | 53,927 | 2,953 ms |
| perp (bookTicker, E) | 04 Dec 15:10:15 | 10 s | 25,563 | 1,686 ms |
| perp (bookTicker, E) | 04 Dec 15:16:05 | 2 s | 2,609 | 1,172 ms |
| perp (bookTicker, E) | 04 Dec 18:00:21 | 31 s | 114,660 | 3,106 ms |
| perp (bookTicker, E) | 04 Dec 18:01:04 | 1 s | 1,986 | 1,022 ms |
| perp (bookTicker, E) | 04 Dec 18:01:09 | 39 s | 112,809 | 6,204 ms |
| perp (bookTicker, E) | 04 Dec 18:02:30 | 65 s | 211,137 | 4,418 ms |
| perp (bookTicker, E) | 04 Dec 18:07:46 | 1 s | 1,505 | 1,069 ms |
| perp (bookTicker, E) | 04 Dec 18:30:01 | 19 s | 35,260 | 2,436 ms |
| perp (bookTicker, E) | 04 Dec 18:53:38 | 9 s | 35,657 | 2,079 ms |
| perp (bookTicker, E) | 04 Dec 20:03:50 | 3 s | 5,865 | 1,098 ms |
| perp (bookTicker, E) | 04 Dec 20:22:39 | 1 s | 490 | 1,024 ms |
| perp (bookTicker, E) | 04 Dec 20:24:07 | 21 s | 49,885 | 3,115 ms |
| perp (bookTicker, E) | 04 Dec 20:30:01 | 20 s | 65,520 | 2,246 ms |
| perp (bookTicker, E) | 04 Dec 20:31:26 | 20 s | 55,367 | 1,787 ms |
| perp (bookTicker, E) | 04 Dec 20:32:09 | 7 s | 24,700 | 1,227 ms |
| perp (bookTicker, E) | 04 Dec 20:32:32 | 0 s | 260 | 1,079 ms |
| perp (bookTicker, E) | 04 Dec 20:33:03 | 6 s | 21,078 | 1,251 ms |
| perp (bookTicker, E) | 04 Dec 20:33:23 | 6 s | 21,806 | 1,490 ms |
| perp (bookTicker, E) | 04 Dec 20:50:02 | 4 s | 13,616 | 1,375 ms |
| perp (bookTicker, E) | 04 Dec 20:55:02 | 4 s | 13,544 | 1,329 ms |
| perp (bookTicker, E) | 04 Dec 21:46:07 | 15 s | 40,796 | 2,759 ms |
| perp (bookTicker, E) | 04 Dec 22:02:57 | 16 s | 48,410 | 2,593 ms |
| perp (bookTicker, E) | 04 Dec 22:40:26 | 31 s | 92,019 | 4,650 ms |
| perp (bookTicker, E) | 04 Dec 22:45:41 | 8 s | 19,404 | 1,751 ms |
| perp (bookTicker, E) | 04 Dec 22:46:03 | 0 s | 175 | 1,038 ms |
| perp (bookTicker, E) | 04 Dec 22:46:36 | 15 s | 19,417 | 2,577 ms |
| perp (bookTicker, E) | 04 Dec 22:47:01 | 228 s | 491,382 | 19,086 ms |
| perp (bookTicker, E) | 04 Dec 23:00:02 | 0 s | 432 | 1,054 ms |
| perp (bookTicker, E) | 04 Dec 23:06:06 | 33 s | 122,247 | 2,275 ms |
| perp (bookTicker, E) | 04 Dec 23:06:53 | 968 s | 2,739,265 | 97,056 ms |
| perp (bookTicker, E) | 04 Dec 23:26:20 | 6 s | 15,440 | 1,534 ms |
| perp (bookTicker, E) | 04 Dec 23:38:56 | 47 s | 136,008 | 4,676 ms |
| perp (bookTicker, E) | 05 Dec 00:57:03 | 21 s | 79,621 | 2,870 ms |
| perp (bookTicker, E) | 05 Dec 02:12:11 | 7 s | 24,875 | 1,736 ms |
| perp (bookTicker, E) | 05 Dec 10:01:42 | 1 s | 2,752 | 1,070 ms |
| perp (bookTicker, E) | 2 more short episode(s), < 100 rows | | | |

### Collector lag

From `events.jsonl`. Loop lag is how late a 100 ms sleep wakes up; it bounds how late `ts_local` can be stamped. Per-flush lag is logged since the 2 Dec 14:02 restart.

| | samples | median | p99 | max |
|---|---|---|---|---|
| event-loop lag, max per minute | 5,176 | 40.0 ms | 160.4 ms | 365,054 ms |
| event-loop lag, p99 per minute | 5,176 | 16.7 ms | 40.5 ms | 3,159 ms |
| loop lag during a flush (max) | 4,032 | 33.9 ms | 155.5 ms | 975.4 ms |
| flush duration | 5,108 | 689.5 ms | 2,539 ms | 5,097 ms |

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
| binance_spot | 6 | 6 | 0 | 99.818% |
| binance_um | 10 | 7 | 0 | 99.817% |

### Incident: 2 Dec, machine froze for 6 minutes

Shared VPS, another user's job ran out of memory, machine froze for 6 minutes (15:09:19–15:15:26 UTC). The collector survived but recorded nothing in that window; messages queued meanwhile were read in a burst with `ts_local` up to 365 s late. Those rows lie inside the known gap and are excluded from latency statistics and masked out of the grid. Delivery was already over 1 s late from 15:09:04 as the machine slowed, so the known gap starts there (15:09:04–15:15:26, 382 s). Spot and perp-public reconnected; depth resynced from fresh snapshots. Details: `notes/incidents.md`.

