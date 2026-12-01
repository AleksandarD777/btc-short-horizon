# Raven Challenge: context handover

**Who:** Aleksandar Daskalov (MAFINRISK, Bocconi)
**Written:** 1 Dec 2026, from my planning chats with Claude
**For:** Claude Code on my VPS, which hasn't seen any of this

The brief is `RAVEN_BTC_SHORT_HORIZON_CHALLENGE_2026-11-30_.pdf` in this folder. **Read all of it first.** It is the source of truth. If this file and the brief disagree, the brief wins.

---

## 1. The task in 30 seconds

- Record live Binance BTCUSDT data (spot + perp, `bookTicker` + `aggTrade`) for **at least 72 hours**, written to Parquet with both exchange time and local receive time on every record.
- Forecast the **spot mid-price log return 5s and 30s ahead**, on a 1-second grid, in basis points.
- Evaluate it honestly and explain it.
- **Due 7 Dec 2026, 13:00 CET.** Budget is 15–20 hours of work (25 max).

**Predictive performance is worth 0% of the grade.** What counts: engineering 25%, rigour 25%, collector 15%, modelling 15%, writing 10%, judgement/commit history 10%. A clean R² of 0.003 beats a leaky 0.4.

---

## 2. Do this first

1. **Get the collector running today.** Data piles up by the clock. Every hour lost is data I never get back.
2. **tmux keeps the session alive, but it won't restart a crashed process.** The collector needs its own restart loop (or systemd) plus logging.
3. Set up the git repo and commit early and often. A single big commit at the end is the one thing they say they read as negative.

---

## 3. Rules I can't break

- **Information boundary.** A feature for y(t) can only use data with *local receive time ≤ t*. Watch for off-by-one `shift`s, centred or right-closed rolling windows, and scalers fitted before the split.
- **Frozen holdout.** The last 20% of the data, by time. Don't look at it until the end. Evaluate it **once**, as the last substantive commit.
- **DECISIONS.md is committed before any modelling code.** The draft already exists (see section 5).
- **AI_USAGE.md** records where AI helped, and one time it led me wrong. I have to be able to explain every line in a 30–45 min walkthrough, so **keep code simple and readable over clever.**

---

## 4. Collector notes

- **Streams:** spot and perp `bookTicker` + `aggTrade` (required). Also worth collecting from the start, since they're cheap: `depth@100ms` (the brief's "should"), plus perp `markPrice@1s` and `forceOrder`.
- **Timestamps:** stamp `ts_local` (µs) *before* parsing. **Spot `bookTicker` has no exchange timestamp**, only an update ID.
- **Storage:** buffer in memory and flush every 30–60s as **new** Parquet part files, since you can't append to Parquet. Use zstd compression and partition by `venue/symbol/date/hour`.
- **Robustness:**
  - Handle ping/pong keepalives and the scheduled 24h disconnects.
  - Reconnect with gap logging.
  - Resync the depth book from a snapshot after every reconnect (never resume it), and emit a `book_valid` flag.
- **Health:** count messages per stream and alert if a stream goes silent. Binance routing has changed before, and a dead subscription raises no error.
- I need a **data-quality report** at the end: volume, uptime, gaps, message rates, anomalies (duplicates, crossed books, etc.).

---

## 5. My research idea (already decided)

**Question:** Do Polymarket's short-dated "BTC Up or Down" settlements leave a footprint in Binance spot, and does knowing where we are in the settlement cycle help forecast the 5s/30s mid move?

**Why I think it might be true:**
- These contracts settle every 5 min, 15 min and hourly. A trader with a big position near the strike can profit by pushing spot just before settlement, and the pushed price should then revert.
- A paper (Dai, Jia & Yu, 2026) and a practitioner, Teodor Tankov (X thread, Sept 2026), documented this happening.
- On **7 Aug 2026** Polymarket moved the 5- and 15-min markets to **TWAP settlement**. Tankov found the effect dropped sharply but didn't disappear.
- The **hourly** markets reportedly still settle on the Binance 1h candle close, so that's where any surviving effect should show.

**How I test it:**
- **Compare three kinds of boundary:**
  - 5-min boundaries (TWAP-settled)
  - hourly boundaries (single price print)
  - ordinary minute boundaries, as a placebo, since every minute is a kline close anyway
- **Before vs after the reform:** Binance historical aggTrades from before 7 Aug against my live data, as a descriptive comparison of volume, signed flow and |return| in 5s bins around boundaries.
- **Forecasting:**
  1. Ridge baseline on standard features: order-flow imbalance, queue imbalance, spot–perp basis, perp flow.
  2. The same ridge **plus settlement features**: seconds to the next boundary, an "inside averaging window" flag, a "contested" score (how close price is to flipping the outcome, scaled by volatility), and interactions with order-flow imbalance.
- **Report metrics overall and split by regime** (near settlement vs not, contested vs not). The settlement features only apply to roughly 10–20% of seconds, so overall R² will barely move.
- **What proves me wrong:** no excess activity at settlement boundaries vs placebo boundaries in my live data, and no gain from the settlement features out of sample. That's a fine result too: it would mean the TWAP reform worked.

**How settlement fits the every-second forecast:** it doesn't arrive "every 5 minutes". It becomes features that change every second (e.g. seconds-to-boundary counting down 299 → 0), and the model uses them like any other column.

---

## 6. Scope

**In:** Binance spot + perp, the historical archive, a ridge baseline, ridge + settlement features, purged/embargoed walk-forward validation, the optional break-even cost curve if time allows.

**Out (considered and rejected, reasons are in DECISIONS.md):**
- Perp→spot lead-lag *as my idea.* It's the default answer. Perp features still go in the baseline.
- Quarterly futures and options as leaders. They follow by construction.
- Options gamma regime. Interesting, but there's no time to collect the data. It goes in "another week".
- Other venues, on-chain data, a live Polymarket feed.
- GBMs, deep learning, ensembles.

**Fallback idea** if the settlement pipeline stalls: round-number price levels (stops clustering at $500 / $1,000 levels).

**Maybe, only if time allows:** a move / no-move logistic model (many 5s labels are exactly zero), and a HAR-style model for |y|.

---

## 7. Build order

1. Collector running → data-quality checks
2. 1s grid + targets, with **unit tests for the information boundary**
3. Ridge baseline + validation scheme (pre-holdout data only). This alone is already a complete submission.
4. Settlement features + boundary analysis + historical comparison
5. Notebook narrative, written as we go
6. Freeze → one holdout evaluation → README, DECISIONS.md, AI_USAGE.md, CV.pdf → invite `raven-competition` as a collaborator

**Compute:** ridge is a dot product of about 30 numbers, so speed isn't an issue. Research code can use pandas. If we show a live/online version, features should use running sums rather than recomputing windows. A small per-update latency benchmark is a nice touch.

---

## 8. Things I must be able to explain myself

1. The target, and why features use receive time
2. Overlapping labels, and why random CV is wrong here (purging/embargo)
3. What ridge's penalty does and how it was chosen
4. What an interaction term means
5. Why metrics are split by regime
6. The settlement vs placebo, before vs after logic
7. What result would have proved the idea false

**When you write code, explain the non-obvious lines to me.** Prefer clear over compact.

---

## 9. Still open

- [ ] TWAP length for 5-min contracts: sources say 30s or 60s. Check Polymarket's live market rules.
- [ ] Confirm the hourly contracts still resolve on the Binance BTCUSDT 1h close.
- [ ] Read Dai, Jia & Yu (arXiv 2606.31675) directly: window definitions, and whether they used spot or perp.
- [ ] Shorten DECISIONS.md. The current draft is too long for my taste.
- [ ] Commit DECISIONS.md before any modelling code.
