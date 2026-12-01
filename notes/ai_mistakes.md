# AI mistakes log

One line each: what the assistant got wrong, and how it was caught.

- 2026-12-01: Claude planned the flush as "Parquet write in asyncio.to_thread, so the loop never blocks" without flagging that dict→Arrow conversion holds the GIL. The new loop-lag probe showed 228 ms stalls at each flush; fixed by converting in 2000-row slices on the loop.
