# Freeze checklist (Sun 6 Dec)

Run in order. Each research step under the memory cap:
`systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven uv run python ...`

1. **Stop the collector** at 08:00 UTC: `systemctl --user stop raven-collector`.
   Check the last files are complete (status.py), add any new gap to
   `config/known_gaps.toml`. Comment out the two `notify.sh` lines in
   `crontab -e`, or the every-minute check alerts on the silent streams.
   (6 Dec: stopped late, at 09:42; harmless, the pipeline ignores data after
   `collection_stop`.)
2. **Full pipeline on all pre-holdout data:** `scripts/run_pipeline.py`
   (from raw: quality report, grid, features, series, exploration, alpha check,
   baseline, clock, costs). If the alpha check fails, accept the alphas it
   picked (decided 3 Dec, so freeze day has no judgement calls): copy them into
   `config/research.toml`, add one line to DECISIONS, commit, and rerun the
   pipeline from `--from derived`. The rehearsal on 3 Dec already saw y30 clock
   move from 100000 to 10000.
3. **Read every report** for anything odd; rerun nothing selectively.
4. **Sample:** `scripts/make_sample.py`; remove the `sample_data/` line from
   `.gitignore`; check the sizes; from a fresh clone run
   `DATA_DIR=sample_data/pre_holdout uv run python scripts/run_pipeline.py --from derived`
   and confirm `git diff reports/` is empty.
5. **Commit** reports, figures and `sample_data/`. Push. This is the frozen state.
6. **Holdout, once:**
   - `scripts/build_grid.py --holdout`
   - `scripts/build_features.py --holdout`
   - `scripts/run_holdout.py --holdout`
7. **Commit `reports/holdout.md` and `reports/holdout_key.json`** (it fills the
   notebook's holdout column) as the last substantive commit. Push.
8. After that only text: README, notebook, AI_USAGE. No code or config change
   that would affect results.
   - Re-execute the notebook (it reads the sample and `reports/holdout.md`),
     then `uv run ruff format notebooks/report.ipynb`: the generator's cells
     are not ruff-formatted.
   - **Re-read every claim**, not just the numbers, in the notebook text, the
     README findings and the "results at a glance" list, against the final
     reports. The text was written on 2 Dec data, and 3 Dec already changed the
     story: the baseline is much weaker in the busy market (still positive in
     every period), the size hint's range left zero, and the clock slightly
     hurts at 30 s. Rewrite the findings once, on the final data.
   - Remove the README "preliminary" note.
   - Add time spent (hours) to the README.
9. Mon 7 Dec: fresh clone, run the sample command, add `CV.pdf`, invite
   `raven-competition` before 13:00 CET.
