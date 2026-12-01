# AI mistakes log

One line each: what the assistant got wrong, and how it was caught.

- 2026-12-01: Claude planned the flush as "Parquet write in asyncio.to_thread, so the loop never blocks" without flagging that dict→Arrow conversion holds the GIL. The new loop-lag probe showed 228 ms stalls at each flush; fixed by converting in 2000-row slices on the loop.
- 1 Dec: Pasted a stray interactive `git checkout -p` into a test command; it got no input and discarded nothing, but it could have reverted uncommitted work. Checked `git status` before going on.
