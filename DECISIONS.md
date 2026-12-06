# DECISIONS.md

My running log. Newest entries at the bottom.

---

## 1 Dec: Research question

**Does Polymarket settlement leave a footprint in Binance spot, and does it help forecast the 5 s and 30 s mid move?**

**Why I think so:** Polymarket's "BTC Up or Down" bets settle every 5 min, 15 min and hour. A big holder near the strike can push spot for a few seconds before settlement to flip the result, and the price should then revert. This is documented (Dai, Jia & Yu 2026; Teodor Tankov on X, Sept 2026). On 7 Aug 2026 the 5 and 15 min bets switched to an average price over a window (TWAP), and pushing dropped but didn't vanish. Hourly bets still settle on the Binance 1 h candle close, so any surviving effect should show there.

**How I test it:**
- Compare activity around 5 min boundaries (averaged), hourly ones (single price) and plain minutes (placebo: every minute is a candle close anyway).
- Compare before and after the reform, with Binance history before 7 Aug and my live data after.
- Forecast: a ridge baseline, then the same ridge plus settlement features.
- Report results overall and split by regime (near settlement or not).

**What proves me wrong:** no extra activity at settlement boundaries beyond the placebo, and no out-of-sample gain. That is still a result: the reform worked.

---

## 1 Dec: What I didn't pick

My first idea was leader and follower using only Binance. The perp has the most volume and surely leads; spot follows, but "perp leads spot" is already on the brief's list. Quarterly futures and options are priced off spot and perp, so they follow too.

Options could still tell the *regime*: dealers long gamma damp moves, short gamma amplify them. But I can't see dealer positions, gamma changes slowly, and it needs a new collector. Goes to "another week". Other exchanges are on the brief's list too, and on-chain data is far too slow for 5 seconds.

So I chose Polymarket settlement: a clear reason someone would move spot at a known time. Also left out: a live Polymarket feed (a fragile third source; I estimate closeness to the strike from Binance) and round-number price levels (my backup idea).

---

## 1 Dec: Model and speed

- **Ridge.** About a week of strongly autocorrelated data. A linear model with interaction terms answers my question directly ("does order flow mean something different near settlement?"), and every weight can be read and explained. Anything fancier has to beat it to stay.
- **Speed is not an issue.** A forecast is a dot product of about 30 numbers, with features kept as running sums.

---

## 1 Dec: Late start on data collection

My collector wasn't running on day 2. I had an exam with a lockdown browser, so my laptop was out, and setting up a VPS for the first time took much longer than expected. I should still get well over 72 hours. Next time I'd get a collector running on day 1, even for a few hours.

---

## 1 Dec: Checked the settlement rules

Sources disagreed, so I looked it up. **5 min bets:** the averaging window was 30 s from 7 Aug and 60 s from 14 Aug, for both open and close. So the 60 s before and after each boundary matter. **Hourly bets:** still a single Binance candle close, so pushing should still work there.

---

## 1 Dec: Collector design

- **Three connections, not two.** Since 23 Apr 2026 Binance splits perp streams by path (`/public` for quotes and depth, `/market` for trades, mark price and liquidations). The old URL connects and silently delivers nothing.
- **Raw data only, no live order book.** I store every depth change and regular snapshots and rebuild books offline. A bug in a live book corrupts data forever; a bug in offline code can be fixed and rerun.
- **Prices as float64, not strings.** Binance's prices fit exactly, and strings would need parsing at every later step.
- **`run_id` and `conn_id` on every row**, so every restart and reconnect, where the book must be resynced, is visible.
- **The liquidation stream may be silent for long.** Binance only sends a BTCUSDT liquidation when one happens, so its silence warning is 30 min. I checked the routing works on the market-wide stream.

---

## 1 Dec: What ts_local actually measures

`ts_local` is stamped when my code gets the message, so a busy loop stamps late. The collector measures its own loop lag every minute. The first run showed flushes stalling the loop up to 228 ms, because converting rows to Arrow holds the Python lock even in a thread. Converting in small slices on the loop fixed it. Rejected: flushing more often (six times more files).

The network path from my EU VPS to Binance adds about 110–170 ms, so any perp-to-spot timing I measure includes it.

---

## 1 Dec: Which exchange time is ts_exchange?

Binance sends two times on trades: event time (when it pushed the message) and trade time (when the match happened). `ts_exchange` is always event time; trade time is kept as `ts_trade`. Perp trades are batched every 100 ms, so the two can differ. Features use neither: only `ts_local`.

---

## 2 Dec: The daily 24h seam

Binance closes every connection after 24 h, losing 1–2 s each time.

- **Reconnect at once** after such a close. Rejected: a second overlapping connection, which saves about a second a day but needs de-duplication I couldn't test this week.
- **Restart at about HH:02:30 UTC** when deploying, so the 24 h seams fall between 5 min boundaries, away from the settlement windows.
- **Trades backfilled from Binance are for the quality report only**, never features: they have no `ts_local`, so I couldn't have seen them in time.

---

## 2 Dec: Shorter restart gap

Restarts left a 10–12 s gap because the websocket library waited up to 10 s for each close. Now it waits 1 s. It goes live with the next restart that is needed anyway.

**Known gaps go in `config/known_gaps.toml`**, with exact edges and a reason, not in the machine event log. Restarts also show as a `run_id` change, so the list is a cross-check.

---

## 2 Dec: Out-of-memory freeze and tomorrow's restart

The VPS is shared. Another user's job ran out of memory and froze the machine for 6 minutes, and the collector lost that data (`notes/incidents.md`). My research jobs now run capped at 6 GB and read data an hour or a day at a time.

**The 3 Dec restart at 15:02:30 UTC counts as needed:** it applies the shorter close wait and moves two connections' 24 h seams out of a settlement window, where the freeze had put them.

**Update, same day:** the other user will rarely use the VPS, so I treat the freeze as a one-off and skip the extra server protections. The 6 GB cap and chunking stay.

---

## 2 Dec: Refined the research question (before any modelling)

My placebo was wrong. Every 5 min boundary is also a 5 min candle close, and many bots trade on candle closes. So extra activity at :00 and :05 could be bots, not Polymarket.

This is already documented: Kim & Hansen (2026, *The Quarter-Hour Effect*) find bursts on Binance perps at 1, 5 and 15 min marks, strongest on the hour, in the first seconds *after* the boundary, from before Polymarket's short bets existed. Hansen, Kim & Kimbrough (2021) also found that this periodicity improves volatility forecasts out of sample. So I widened the question:

**Do round clock times (1, 5, 15, 60 min) bring extra activity in Binance spot, and does knowing where we are on that clock help forecast the 5 s and 30 s mid move?**

For the forecast I don't need to know *why* the effect exists. What's new: they study perps at longer horizons; I look at spot, on a 1 s grid, with order-book features.

**Polymarket stays as a sub-question**, separated by timing: algorithms fire *after* the boundary, settlement pushing would come *before* it. I changed the question because of a confound I reasoned about, before looking at any boundary data.

---

## 2 Dec: What I expect, and my one primary test

I expect the clock to help predict the *size* of moves near boundaries, much less their *direction*: Kim & Hansen found some direction predictability, but at longer horizons and too small to trade.

**Primary test (written before running it):** ridge plus clock features against the ridge alone (Diebold–Mariano test on squared errors), on 5 s moves, on seconds within 60 s after a 5, 15 or 60 min boundary, out of sample. Everything else is secondary.

**Rule for a "contested settlement" feature:** I add it only if the event study shows extra activity just *before* 5 min or hourly boundaries, beyond the placebo. Otherwise it goes to "another week".

---

## 2 Dec: Scope for the remaining time

The VPS and collector took a good part of my budget, so I'm cutting.

**In:** quality report; 1 s grid, targets, gap mask, information-boundary tests; four exploration plots; ridge baseline with purged walk-forward and two benchmarks; clock features with regime splits, resampled confidence bands and one formal test; a break-even cost curve, since the signal matters more to a market maker than a taker.

**Out, for "another week":** comparing Binance history across Polymarket's launch and its reform (the one I most regret); the contested-settlement feature; round trade sizes as a feature; a feature-delay curve; volatility by hour and other checks; other model types and options gamma.

---

## 2 Dec: Holdout cutoff

I stop collecting on Sun 6 Dec at 08:00 UTC, about 108 hours in all. The last 20% starts at **5 Dec 10:24 UTC**, fixed in `config/` and committed before any exploration. The holdout is almost all weekend, when crypto is quieter, so I expect its numbers to differ; it tests how the model holds up under that shift.

---

## 2 Dec: Boundary event study, how I test H1 and H2

**Classes:** hourly, 15 min, 5 min and minute-only boundaries, so none counts twice. Placebo: the same windows around :30 of every minute.

**H1, pushing before settlement:** activity in the last 10 s before the boundary against a baseline further back, the same for all classes. Aligned on exchange trade time, because the candle close is defined there; this is description, not a feature.

**H2, reversal after settlement:** an estimate per class and one pooled across classes, each against the placebo. With so few hourly boundaries, only the pooled estimate can detect an effect the size of Dai, Jia & Yu's.

**Confounds:** perp funding settlements (00, 08, 16 UTC) are flagged and reported with and without.

---

## 2 Dec: What the first day of data says (exploration, before any model)

**Threshold θ for scoring direction:** 1 bp for 5 s and 2.5 bp for 30 s, with a range around each. A third of 5 s moves are exactly zero and the tails are heavy, so I also report a rank correlation.

**Purge and embargo**, following López de Prado's *Advances in Financial Machine Learning*: 30 s purge (the target window) and 60 s embargo; beyond the target overlap, autocorrelation is tiny.

**Spot and perp:** almost all co-movement is within the same 100 ms, with perp slightly ahead. On a 1 s grid that only helps through the latest perp returns, so the baseline gets them.

**H1 (first look):** no extra activity before any boundary class, but a clear burst right after, bigger for bigger boundaries. So the contested-settlement rule does not trigger, and the clock features target the size of moves after boundaries.

---

## 2 Dec: Clock features enter through interactions

The effect comes after the boundary and is about size, not direction. So clock features enter the ridge mainly as interactions, not on their own, and "the clock predicts the size of 5 s moves" becomes a secondary result. Confidence bands now resample whole hours.

---

## 2 Dec: Simplified the scope

The plan had too many branches, so I cut it to one chain: data → target → baseline (what pushes the price right now) → does the clock add anything? Polymarket becomes a side note.

Dropped: deeper book levels, the reversal test (too few events), and volatility features in the baseline (they predict size, not direction).

Two fixes. The :30 placebo sat right after a minute burst and made every boundary look quiet, so I compare against plain minute boundaries instead. And I train on clipped targets but score on raw ones.

The clock now enters as one flag (within 60 s after a 5, 15 or 60 min boundary) times the imbalance and order-flow features. The size idea is tested against a volatility baseline.

---

## 2 Dec: Baseline setup

Walk-forward: 12 h first training stretch, 6 h test periods, 90 s gap (30 s purge plus 60 s embargo). Shrinkage picked on the last part of each training stretch. A forecast of exactly zero counts as a coin flip for direction, so every model is scored on the same rows. Naive benchmark: a fixed multiple of the last 1 s perp return, fitted in each fold.

---

## 3 Dec: Feature decile check

I added the decile plot after the baseline, as a check; it confirmed every feature's direction, so nothing changed. It should have come first; my mistake. Added to "another week": nonlinear versions of features that matter only in their tails.

---

## 3 Dec: Clock result (first look)

Knowing I'm in the minute after a boundary doesn't help predict the direction of the next 5 s: the gain is about zero. After hourly boundaries there's a hint, from very few hours. The clock helps a little with how *big* the next move is, steady across folds but borderline. I judge this by resampling whole hours, because errors cluster after a boundary.

---

## 3 Dec: Ridge α fixed at 1

Picking the shrinkage on the last few hours of each training stretch chose heavy shrinkage in two folds by chance, and they did worse. With so many rows the ridge hardly needs shrinkage, so I fix it low. It helps 5 s; 30 s does slightly worse, and its clock model now overfits.

---

## 3 Dec: One α per target and model

Picking shrinkage inside each fold was noisy. I now pick one value per target and model on the whole validation period: 5 s needs almost none, 30 s a lot. The clock never helps direction at either end of the range. Those validation numbers flatter a little; the holdout is the clean test.

---

## 3 Dec: Delayed perp quotes are dropped, not shifted

At busy moments Binance sent perp quotes up to 48 s late. Shifting them back would use books before we had them. I drop the affected seconds instead and report how many.

---

## 3 Dec: Trimmed the evaluation output

The project felt messy. I checked every report against the brief's required metrics and kept all of those, removing only noise: a second version of a test, a CSV tool from day one, and duplicated fold setup. No result changed.

---

## 3 Dec: Added a feature-delay curve

I first cut it. Then I asked what a practitioner would want first: how fast the signal fades. So the same model is now fed its features up to 10 s late. Most of the skill is gone after one second, so speed matters below my 1 s grid.

---

## 4 Dec: Showed model weights and forecast calibration

A practitioner would ask what drives the forecast and whether its size can be trusted. So the notebook shows each feature's weight across test periods, and the average move against the forecast in ten groups. I did not try a tree model: it adds a dependency and tuning, and the ridge already answers the question.

---

## 6 Dec: Accepted the shrinkage picked on the final data

On all the data the shrinkage check picked new values: 1000 for both 5-second models and 10000 for the 30-second clock model. On 3 Dec I had decided to accept whatever it picks at freeze, so freeze day has no judgement calls. At 5 seconds the choice barely matters.

---

## 6 Dec: Two figures and one sentence after a self-review

After the holdout I read the repo as a reviewer would. Two things a reader needs were missing: one picture of the market over the whole period (price, hourly volatility, test folds, gaps and late stretches, holdout marked but not shown), and the four boundary classes side by side on one event-study figure instead of fifteen panels. One sentence was wrong: the Diebold–Mariano lag of 5 covers the 5-second label overlap, not the 30-second one, so that column is indicative only. Nothing in the model, the data, the targets or the holdout changed.
