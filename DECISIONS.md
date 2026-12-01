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
 