# AI mistakes log

One line each: what the assistant got wrong, and how it was caught.

- 2026-12-01: Claude planned the flush as "Parquet write in asyncio.to_thread, so the loop never blocks" without flagging that dict→Arrow conversion holds the GIL. The new loop-lag probe showed 228 ms stalls at each flush; fixed by converting in 2000-row slices on the loop.
- 1 Dec: Pasted a stray interactive `git checkout -p` into a test command; it got no input and discarded nothing, but it could have reverted uncommitted work. Checked `git status` before going on.
- 2 Dec: Told the user there were "about 44 h" of data at 16:04 UTC on 2 Dec; it was ~20 h (capture started 1 Dec 20:00 UTC). Caught when the quality report printed 20.8 h elapsed.
- 2 Dec: First version of the book_valid check reported 99.999% coverage, above the 99.49% uptime: it counted the freeze and the time between connections as "valid". Caught by comparing the two numbers; fixed before reporting.
- 2 Dec, step 5: my first "break each test once" round was invalid: restoring a file to the same size in the same second left Python's stale bytecode in place, so one break showed up as a different test failing, and the ratio test passed a break because its baseline was all ones. Reran with bytecode off and a stronger test.
- 2 Dec: Wrote two wrong expected values in the funding-window test (both edges of a half-open window); the code was right. Caught when the new test failed before any break.
- 2 Dec, baseline: scored forecasts of exactly 0 as wrong in directional accuracy, which put the naive model at 0.31 despite a positive IC. Caught by that mismatch; a no-call now counts as 0.5.
- 2 Dec, baseline: the ridge alpha grid stopped at 10⁴ and most folds chose the edge. Caught by reading the per-fold alphas; grid extended to 10⁶.
- 2 Dec, baseline: the beta test used y = 2x, which can't tell a fit with an intercept from one without, so a broken beta passed. Caught in the break round; the test now uses y = 2x + 5.
- 3 Dec, clock: expected t = 00:59:59 to follow a 15 min boundary; the last boundary is 00:55, a 5 min one. The code was right; caught when the new test failed before any break.
- 3 Dec, alpha: wrote a test expecting the clock flag on at 1000 s past the hour (100 s after :15, so off). The code was right; caught when the new test failed before any break.
- 3 Dec, cleanup: a file staged earlier with git rm slipped into an unrelated commit ("Use one Newey-West lag"). Caught by checking the commit's file list before pushing; redid the two unpushed commits.
- 3 Dec, late-delivery drop: added perp aggTrade to LATE_STREAMS but not to the streams scan_other reads, so it was never checked, and I told the user it 'added none'. Caught by the /simplify review; fixed, with an assert that every late stream is read. The drop count happened to stay the same.
- 3 Dec, notebook: wrote 'if I feed the features one second late, most of the skill disappears' with no committed result behind it. Caught while reviewing the notebook as a professional reader would; removed until the delay curve backs it.
- 3 Dec, delay curve: same escaping slip as in explore.py (a "\n" in a heredoc became a real newline, breaking a string). Caught at once by the syntax error; fixed before any run.
- 4 Dec, calibration: wrote that the 5 s points 'sit on the diagonal, from the most negative group to the most positive' and that only the largest 30 s forecasts overshoot. The table shows the most negative 5 s group's band misses its forecast, and the 30 s middle groups sit below the diagonal too. Caught by /code-review; softened the README and notebook.
- 6 Dec, DECISIONS: wrote that the 5 s error barely changes "across the range" of shrinkage; it holds only from 0.1 to 1000. Caught by rereading alpha.md before pushing; amended.
