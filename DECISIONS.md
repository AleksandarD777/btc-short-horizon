# DECISIONS.md

My running log. Newest entries at the bottom.

---

## 1 Dec: Research question

**Does Polymarket settlement leave a footprint in Binance spot, and does it help forecast the 5s/30s mid move?**

**Why I think so:**
- Polymarket has "BTC Up or Down" contracts that settle every 5 min, 15 min and hour.
- If you hold a big position and the price is near the strike, you can push spot for a few seconds before settlement to flip the result. The pushed price should then revert.
- This was documented: Dai, Jia & Yu (2026) and Teodor Tankov (X thread, Sept 2026).
- On 7 Aug 2026 Polymarket switched the 5 and 15 min contracts to TWAP settlement. Tankov found the pushes dropped a lot but didn't disappear.
- The hourly contracts still settle on the Binance 1h candle close, so if the effect survives anywhere, it should be there.

**How I test it:**
- Compare activity around three kinds of boundary:
  - 5 min boundaries (TWAP)
  - hourly boundaries (single print)
  - normal minute boundaries (placebo, since every minute is a candle close anyway)
- Compare before vs after the reform, using Binance historical trades before 7 Aug and my live data after.
- For the forecast: a ridge baseline, then the same ridge plus settlement features (seconds to next boundary, inside the TWAP window or not, how close the price is to flipping the outcome).
- Report metrics overall and split by regime (near settlement vs not).

**What proves me wrong:** no extra activity at settlement boundaries vs the placebo, and no gain from the settlement features out of sample. That's still a result: it means the reform worked.

---

## 1 Dec: What I didn't pick

My first idea was leader/follower dynamics using only Binance. What instruments do I have?

- **Perp.** Most volume, most leverage. Almost surely the leader.
- **Spot.** Probably follows the perp. That's my target, so perp features go in the baseline either way. But perp leads spot is already on the list of ideas, so it's not my question.
- **Quarterly futures.** Low volume and priced off the perp. Surely a follower, so no point collecting them.
- **Options.** Market makers price them off spot and perp, so they follow too. Pointless as a leader.

Then I thought maybe options matter, just not as a leader. Dealers hedge their options in spot and perp. If they're long gamma they buy dips and sell rallies, which damps moves. If they're short gamma they chase the price, which amplifies them. So options could tell you the *regime*, not the direction. But I can't see dealer positions, gamma changes slowly (only a few regime switches in a week), and I'd need a new collector from day 2. Goes in "another week".

Looking outside Binance: other exchanges are on the list of ideas too, and on-chain data is far too slow for 5 seconds.

That's where I ended up on Polymarket settlement instead: a clear reason someone would move spot at a known time.

Two more things I left out:
- **Live Polymarket feed.** Adds a fragile third data source. I estimate "how close to the strike" from Binance instead.
- **Round-number price levels and hidden liquidity.** Both have a clear mechanism, but settlement gives me a natural experiment (before vs after the reform). Round numbers is my backup.

---

## 1 Dec: Model and speed

- **Ridge.** About a week of data, heavily autocorrelated. A linear model with interaction terms answers my question directly ("does order flow mean something different near settlement?") and I can explain every coefficient. Anything fancier has to beat it to stay.
- **Speed is not an issue.** A ridge forecast is a dot product of ~30 numbers. Features update with running sums. Well under my 0.5s budget per forecast.

---

## 1 Dec: Late start on data collection

My collector isn't running yet on day 2. Two reasons:
- I had an exam at noon today with a lockdown browser, so my laptop wasn't an option for collecting.
- So I set up a VPS. It was my first time doing it and it took much longer than I expected.

Now everything is set up. I'm a bit worried about being behind, but I should still get well over 72 hours before I freeze the data.

Next time I'd get a collector running somewhere on day 1, even just for a few hours, to see how the data comes in as soon as possible.

---

## 1 Dec: Checked the settlement rules

Sources disagreed on the TWAP length, so I looked it up.

- **5 min contracts:** it was 30s from 7 Aug, then changed to 60s on 14 Aug. The open and the close price are both averaged over 60s. So I care about the last 60s before a boundary and the first 60s after it.
- **Hourly contracts:** still settle on the Binance 1h candle (close vs open). No averaging, so pushing the price should still work here.

---

## 1 Dec: Collector design
 
- **Three connections, not two.** Since 23 Apr 2026 Binance routes perp streams by path: bookTicker and depth on `/public`, aggTrade/markPrice/forceOrder on `/market`. I tested the old `fstream.binance.com/stream` URL: it connects fine and delivers nothing, no error. So: spot, perp-public, perp-market.
- **Raw only, no live order book.** I store every diff and a REST snapshot after every (re)connect and every 10 min, and rebuild books offline. A bug in a live book corrupts data forever; a bug in offline code can be fixed and re-run. Rejected: maintaining the 10-level book live.
- **Prices as float64, not strings.** Binance sends at most 8 decimals and well under 15 significant digits, which float64 round-trips exactly. Strings would make every later step parse again.
- **`run_id` + `conn_id` on every row.** `conn_id` counts reconnects within a process; `run_id` (process start, µs) tells restarts apart. Together they mark every seam where depth must be resynced.
- **forceOrder may be silent.** Binance only pushes it on a BTCUSDT liquidation (at most one per second). Its silence warning is 30 min, not 60 s. Checked the routing is right: `!forceOrder@arr` on `/market` gave 39 liquidations in 80 s market-wide, none on BTCUSDT.

---

## 1 Dec: What ts_local actually measures
 
`ts_local` is stamped when the asyncio loop hands the message to my code, not when the kernel received it. If the loop is busy, messages wait in the socket and are stamped late. So the collector measures its own loop lag every minute (sleep 100 ms, record how late it wakes; max and p99 go to `events.jsonl`).
 
First run: flushes stalled the loop up to 228 ms, even though the Parquet write ran in a thread, because converting Python dicts to Arrow holds the GIL. Now the conversion runs on the loop in 2000-row slices and only compression/fsync/rename go to the thread. Max lag is now ~30–45 ms, p99 under 10 ms. Rejected: flushing every 10 s (also helps, but 6x more files).
 
Also: `ts_local − ts_exchange` is ~110–170 ms. The clock is NTP-synced to under 1 ms, so that is the network path from my EU VPS to Binance. Any perp→spot timing I measure includes it.

---

## 1 Dec: Which exchange time is ts_exchange?
 
Binance sends two times on aggTrade: `E` (event time, when Binance pushed the message) and `T` (trade time, when the match happened). `ts_exchange` is `E` on every table, so it always means the same thing; `T` is kept as `ts_trade`. From the first ~40k trades: spot E−T is 0 ms at the median (12 ms p99); perp E−T reaches 151 ms at p99, because the perp aggTrade stream is batched every 100 ms. So for "when did the trade happen" use `ts_trade`; for features, neither: only `ts_local`.

---

## 2 Dec: The daily 24h seam

Binance closes every connection after 24 h. Each close loses ~1–2 s of every stream on that connection; Binance doesn't replay, so nothing is duplicated.

- **Reconnect at once** when the server closes a connection that was up ≥ 60 s. The 1 s backoff only made the seam longer. Rejected: opening a second, overlapping connection before 24 h. It saves ~1 s a day but needs two live connections per stream and de-duplication, hard to test this week.
- **Restart at ~HH:02:30 UTC** when deploying. The 24 h seams then fall mid-way between 5-min boundaries, 90 s from the nearest 60 s TWAP window, instead of on top of one. The first run had them at 20:00:41, inside the window after an hourly boundary. This holds until an unplanned reconnect moves a connection's 24 h clock; the next deploy re-aligns it.
- **Trades backfilled from Binance REST are for the data-quality report only** (how many trades a seam lost), never for features: they have no `ts_local`, so I couldn't have seen them in time.

---

## 2 Dec: Shorter restart gap

A restart stops recording at once, then the websockets library waited up to 10 s (its default `close_timeout`) for Binance to confirm each close. Both restarts so far left a 10–12 s gap. Now `close_timeout = 1 s`, so a restart costs ~2–3 s. It goes live with the next restart that is needed anyway, not on its own.

**Known gaps go in `config/known_gaps.toml`**, not in `events.jsonl`. The event log stays a pure machine record; the hand-kept list holds each gap's exact edges (from the data) and its reason. Restarts are also visible as a `run_id` change, so the list is a cross-check, not the only source.

---

## 2 Dec: Out-of-memory freeze and tomorrow's restart

The VPS is shared. Another user's job ran out of memory (10.7 GB of 12 GB, no swap) and the machine froze from 15:09:19 to 15:15:26 UTC; the collector lost 6 min (see `notes/incidents.md`). Because we share 12 GB, my research jobs now run capped at 6 GB and read data per hour/day; the VPS gets 2 GB swap and earlyoom; the collector gets `OOMScoreAdjust=-500`.

**Restart at 15:02:30 UTC on 3 Dec counts as needed.** It applies `OOMScoreAdjust` and the 1 s `close_timeout`, and moves the 24 h disconnects of spot and perp-public away from 15:15:26, which the freeze had put inside the 60 s window after a 5-min boundary.

**Update, same day:** the other user will rarely use the VPS, so the freeze is treated as a one-off. No earlyoom and no `OOMScoreAdjust` (a user service can't lower its score without a root step; I dropped the line rather than leave a silent no-op). The 6 GB cap and chunking for my research jobs stay. Tomorrow's restart is still needed for `close_timeout` and the 24 h seam timing.

---

## 2 Dec: Refined the research question (before any modelling)

While planning the event study I realised my placebo was wrong. Every 5 min boundary is also a 5 min candle close, and lots of bots trade on candle closes. Normal minute boundaries only close 1 min candles. So extra activity at :00 and :05 could be bots, with no Polymarket involved.

Then I found that this is already documented. Kim & Hansen (2026, *The Quarter-Hour Effect*) show bursts in trades, volume and |returns| on Binance perps at 1, 5 and 15 min marks, strongest at the top of the hour, in 2021–2024, before Polymarket's short markets existed. The bursts are in the first ~10 seconds *after* the boundary, and they link them to algorithms (fewer round trade sizes during bursts). Hansen, Kim & Kimbrough (2021) also found that adding this periodicity improves volatility forecasts out of sample.

So I widened the question:

**Do round clock times (1, 5, 15, 60 min) bring extra activity in Binance spot, and does knowing where I am on that clock help forecast the 5s/30s mid move?**

This covers candle-close bots, scheduled algorithms, funding and prediction-market settlements together. For the forecast I don't need to know *why* the effect exists. The features are the same either way.

What's new compared to Kim & Hansen: they only look at perps, at longer horizons. I look at spot, on a 1s grid, with order-book features.

**Polymarket is still in, as a sub-question.** Timing separates the two stories:
- scheduled algorithms fire *after* the boundary
- settlement pushing happens *before* it (last ~10s)

So I measure the window before and the window after each boundary separately.

I changed the question because of a confound I reasoned about, not because of results. I hadn't looked at any boundary data yet.

---

## 2 Dec: What I expect, and my one primary test

What I expect: clock features will help predict the *size* of moves near boundaries (volatility bursts). Predicting the *direction* is much less likely. Kim & Hansen found some direction predictability, but at longer horizons and too small to trade.

**Primary test (written before running it):** ridge + clock features vs ridge baseline, Diebold–Mariano test on squared errors for y5, on seconds within 60s of a 5, 15 or 60 min boundary, out of sample on the pre-holdout walk-forward folds.

Everything else (y30, other regimes, IC, directional accuracy) I report as secondary.

**Rule for the contestedness feature:** I only add it if the event study shows extra activity in the last ~10s *before* 5 min or hourly boundaries, beyond the placebo and beyond the burst after the boundary. If not, there's nothing for it to explain and it goes to "another week".

---

## 2 Dec: Scope for the remaining time

I've already spent a good part of my budget on the VPS and collector, so I'm cutting.

**In:**
- data-quality report
- 1s grid, targets, gap mask, information-boundary tests
- four exploration plots: target distribution and zeros, target autocorrelation, perp–spot cross-correlation, boundary event study
- ridge baseline with purged walk-forward, zero and naive benchmarks
- clock features in the ridge, results split by regime, block-bootstrap confidence intervals on the headline numbers, one Diebold–Mariano test
- break-even cost curve, because the signal is more relevant to someone making markets than taking

**Out, for "another week":**
1. Historical archive comparison across the Polymarket launch (12 Feb) and the TWAP reform (7/14 Aug). The most interesting thing I'm cutting.
2. Contestedness score (unless the rule above triggers).
3. Round trade-size share as a live feature.
4. Feature-delay curve.
5. Volatility by hour, |r| autocorrelation, rolling vs expanding training window.
6. Logistic / HAR models, options gamma.

---

## 2 Dec: Holdout cutoff

I stop collecting on Sun 6 Dec at 08:00 UTC. Continuous capture started on 1 Dec at 20:00:42 UTC, so that's about 108 hours. The last 20% starts at **5 Dec 10:24 UTC**. Fixed in `config/` and committed before any exploration.

The holdout will be almost all weekend (Sat–Sun), while training is mostly weekdays. Weekend crypto is quieter, so I expect the holdout numbers to differ from validation. I'll treat it as a test of how the model holds up under that shift.

---

## 2 Dec: Boundary event study, how I test H1 and H2

**Classes:** hourly, 15 min (not hourly), 5 min (not 15 min), minute only, so no boundary counts twice. Placebo: the same windows around :30 of every minute.

**H1:** activity (trade count, volume, signed flow) in the last 10 s before the boundary vs a −180…−60 s baseline, the same for all classes, because −60…0 is inside the 60 s TWAP window of the 5 and 15 min contracts. Measured on aggTrade aligned on exchange trade time T: the candle close is defined in exchange time, and this is description, not a feature. Every feature still uses ts_local only.

**H2:** an estimate with a 95% CI per class, plus one pooled coefficient across all classes for power, each against the placebo. Minimum detectable effect (80% power, random-walk approximation, ~86 hourly boundaries before the holdout) for y5: about −0.21 hourly, −0.12 at 15 min, −0.08 at 5 min, −0.03 pooled; roughly 2.5× larger for y30. So Dai, Jia & Yu's −0.10 is only within reach pooled.

**Confounds:** perp funding (00, 08, 16 UTC; 11 of the ~86 hourly boundaries) is the main one, flagged and reported with and without. Late delivery (> 1 s) is a flag on the grid, not a drop; the freeze gap now starts at 15:09:04.

---

## 2 Dec: What the first day of data says (exploration, before any model)

**θ for directional accuracy:** 1 bp for y5 and 2.5 bp for y30 (about 0.6 std each; 35% and 47% of points qualify). Sensitivity 0.5–2 bp and 1–5 bp. 30% of y5 values are exactly 0 and the tails are heavy (excess kurtosis 17 and 8), so I report Spearman IC next to RMSE.

**Purge and embargo:** purge 30 s (the label window), embargo 60 s. y30's autocorrelation is just label overlap up to 30 s and about 0.03 after that, out to 60 s. 60 s costs almost nothing with hour-long folds.

**Spot–perp:** almost all co-movement is within the same 100 ms. Perp leads slightly (correlations 0.22 vs 0.20 at ±100 ms, about 0.1 s). On a 1 s grid that only helps through the most recent perp returns, so the baseline gets perp returns over the last 1 s and 5 s.

**H1 (preliminary, 24 hourly boundaries):** no extra activity in the last 10 s before any boundary class, compared to the :30 placebo. Hourly is +0.06 with CI −0.29…+0.57; the others are slightly negative. There is a clear burst right after boundaries, bigger for bigger boundaries. So the contestedness rule does not trigger for now. I check again at freeze. Clock features target the size of moves after boundaries.

---

## 2 Dec: Clock features enter through interactions

The boundary effect comes after the boundary and is about size, not direction: activity jumps right after it, and nothing shows before it. So clock features (time since the last boundary, by class) enter the ridge mainly as interactions with recent activity and |return|, not on their own. I add "clock features predict |y5|" as a secondary result.

H1 bootstrap bands now resample whole UTC hours, paired with the placebo, and H1 is reported with and without funding windows.

---

## 2 Dec: Simplified the scope

The plan had grown too many branches, so I cut it back to one chain:

1. Data: collector and quality checks.
2. Target: tiny moves, many zeros, fat tails, overlapping labels.
3. Baseline: what pushes the price right now. Only directional features: top-of-book imbalance, order flow imbalance, recent own returns, perp return, basis. Perp-leads-spot and imbalance aren't separate ideas, they're baseline features.
4. My idea: does the clock add anything on top?
5. Polymarket is a side note: no sign of pushing before settlement so far.

Dropped: deeper book levels (no full local book), the reversal test (too few events), and volatility features in the baseline (they predict size, not direction).
Two fixes: the :30 placebo sits 20–30 s after a minute burst, so it made every boundary look quiet. I now compare against plain minute boundaries, which sit at the same seconds of the minute. And I train on winsorised y but evaluate on raw y.

**Notes:** "Order flow imbalance" is two features, named correctly: OFI (Cont et al., from bookTicker best-queue changes) and trade imbalance (signed aggTrade volume). This replaces the interaction part of "Clock features enter through interactions": one flag (within 60 s after a 5/15/60 min boundary) interacts with OFI and top-of-book imbalance, and the size idea becomes the |y5| result, tested against a volatility baseline (recent |return| and trade rate).

---

## 2 Dec: Baseline setup

Walk-forward with a 12 h first training stretch and 6 h test folds (a last fold under 2 h is dropped); 90 s gap = 30 s purge + 60 s embargo. α from an inner time split (last 20% of training, same gap), grid 0.1–10⁶. Directional accuracy counts a forecast of exactly 0 as a coin flip, so every model is scored on the same rows. Naive benchmark: in-fold beta on last-1 s perp return, no intercept.

---

## 3 Dec: Feature decile check

I added the decile plot after the baseline, as a check: it confirmed every feature's direction, so no model changes. It should have come before the baseline; that was my mistake. Added to "another week": nonlinear transforms for tail-only features (1 s returns, 1 s trade imbalance, basis).

---

## 3 Dec: Clock result (first look)

Knowing I'm in the minute after a 5, 15 or 60 min boundary doesn't help predict the direction of the next 5 s. The gain is about zero, and the uncertainty band covers zero. After hourly boundaries there's a small hint, but it rests on only 14 hours of test data. The clock does help a little with how *big* the next move is: about 0.15 bp more, steady across folds, though still borderline. I judge significance by resampling whole hours, because errors cluster inside each minute after a boundary.

---

## 3 Dec: Ridge α fixed at 1

Choosing α on the last few hours of each training window picked heavy shrinkage in two folds by chance, and those folds did worse on test. With so many rows per feature the ridge hardly needs shrinkage, so I fix α at 1. It helps y5. The cost: y30 does slightly worse, and the y30 clock model now overfits.

---

## 3 Dec: One α per target and model

Re-picking α inside each fold on a few hours was noisy (y5 jumped from 0.1 to 10,000). I now pick one α per target and model on the whole validation period. y5 needs almost no shrinkage; y30 needs a lot. The clock result holds at both ends of the range: it never helps direction. The validation period is also what I report on, so those numbers flatter a little; the holdout is the clean test.

---

## 3 Dec: Delayed perp quotes are dropped, not shifted

In busy markets Binance sent perp quotes up to 48 s late. Shifting them back by the delay would use books before we had them, which is lookahead. I drop grid points near late rows instead (1.1% so far) and report how many.

---

## 3 Dec: Trimmed the evaluation output

The project felt messy, so I checked every report against the brief's required metrics first and kept all of those. I removed only what added noise: a second Newey–West lag (the hour-block band is the measure I trust), a CSV export tool from the first day, and four copies of the same fold setup. No result changed.

---

## 3 Dec: Added a feature-delay curve

I first cut it as extra code. Then I wondered what a practitioner would care about first, and that is how fast the signal fades. So the same model is now fed its features up to 10 seconds late. Most of the skill is gone after one second, so speed matters below the 1-second grid I work on.

---

## 4 Dec: Showed model weights and forecast calibration

A practitioner would ask what drives the forecast and whether its size can be trusted. So the notebook now shows each feature's weight across test periods, and how the average move compares with the forecast in ten groups. Both reuse results I already had. I did not try a tree model: it would add a dependency and tuning time, and the ridge already answers the question.

---

## 6 Dec: Accepted the shrinkage picked on the final data

On all the data, the alpha check picked different values than before: 1000 for both 5-second models, and 10000 for the 30-second clock model. I had decided on 3 Dec to accept whatever it picks at freeze, so freeze day has no judgement calls. At 5 seconds the choice barely matters: from 0.1 to 1000 the error changes by less than 0.01%.
