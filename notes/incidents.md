# Incidents

Collector incidents for the data-quality report. Exact gap edges are in
`config/known_gaps.toml`, which the gap mask reads.

## 2026-12-02 15:09:19–15:15:26 UTC: machine froze for 6 minutes (367 s)

**For the report:** shared VPS, another user's job ran out of memory, machine
froze for 6 minutes.


- **What:** the VPS is shared, and another user's job grew to 10.7 GB of
  the 12 GB RAM; with no swap the whole machine stalled until the kernel
  OOM killer killed it at 15:15:22 UTC. The collector was not killed but was
  frozen: no rows in any stream from 15:09:19.105 to 15:15:22.6.
- **Onset:** delivery was already over 1 s late from 15:09:04.437 (first late
  perp bookTicker row; spot and perp aggTrade within 40 ms), up to 3.9 s by
  15:09:19. The known gap starts at 15:09:04.437 so the mask drops it too.
- **Late rows:** messages queued in the socket buffers during the freeze were read
  in a burst from 15:15:22.6 to 15:15:24.5, with `ts_local` up to 365 s after
  `ts_exchange` (~26k rows, mostly perp bookTicker and aggTrade). Their
  `ts_local` is not when they could have been seen; they are inside the gap and
  must be dropped, not used.
- **Connections:** spot and um_public dropped at 15:15:24 (`ConnectionClosedError`)
  and reconnected 1.5 s later (conn_id 2, fresh depth snapshots). um_market
  stayed up. Depth update-ID chains: 0 breaks within any connection.
- **Detected by:** loop-lag event (max 365 s) and per-stream message gaps.
  The kernel log shows the OOM kill.
- **Follow-up:** treated as a one-off (the other user no longer uses the VPS much).
  My research jobs still run capped at 6 GB and chunked (CLAUDE.md). No
  earlyoom or OOM-score change; the VPS now has 16 GB swap, set up outside this project.

## 3 Dec: upstream delays and a disconnect burst

- **Perp bookTicker delays (Binance side):** in busy markets Binance delivered
  perp bookTicker late while depth on the same socket stayed on time:
  09:37–09:44 (worst 26 s), 09:51–10:06 (48 s), 12:09–12:21 (31 s) UTC, plus
  shorter ones on 1 Dec 23:06 (7 s), 2 Dec 11:55 (8 s) and 3 Dec 05:29 / 05:50
  (≤ 5 s), and ~30 blips under 5 s. Event-loop lag stayed normal.
- **Disconnect burst, 13:03:13–13:05:14 UTC:** all three connections hit
  "keepalive ping timeout" and reconnected several times (um_public five times).
  Rows up to 32 s late on every stream just before. Loop lag stayed ≤ 180 ms,
  so the process was not stalled; the network path was. No data loss beyond the
  seams, which the gap mask drops.
- **Handling:** grid points with a row > 1 s late in their windows are dropped
  (DECISIONS, 3 Dec); seams are dropped as before.
