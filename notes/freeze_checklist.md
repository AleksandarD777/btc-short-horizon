# Freeze checklist (Sun 6 Dec)

Run in order. Each research step under the memory cap:
`systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven uv run python ...`

1. **Stop the collector** at 08:00 UTC: `systemctl --user stop raven-collector`.
   Check the last files are complete (status.py), add any new gap to
   `config/known_gaps.toml`.
2. **Full pipeline on all pre-holdout data:** `scripts/run_pipeline.py`
   (from raw: quality report, grid, features, series, exploration, alpha check,
   baseline, clock, costs). If the alpha check fails, stop: decide whether to
   update `config/research.toml` (and say so in DECISIONS) before going on.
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
7. **Commit `reports/holdout.md`** as the last substantive commit. Push.
8. After that only text: README, notebook numbers, AI_USAGE. No code or
   config change that would affect results.
   - Re-execute the notebook (it reads the sample and `reports/holdout.md`).
   - Update the README "What I found" numbers and remove its "preliminary" note.
   - Add time spent (hours) to the README.
9. Mon 7 Dec: fresh clone, run the sample command, add `CV.pdf`, invite
   `raven-competition` before 13:00 CET.
