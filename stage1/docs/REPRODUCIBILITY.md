# Reproducibility: from raw source to every thesis result

Status: **Phase 7, 2026-09-29.** Based on the reproducibility audit of 2026-09-29, run by the
reproducibility-review agent at HEAD f0f3f6b. That audit found every committed table and figure
it could rebuild without a full data rebuild byte-identical, and all 208 hash pins across 21
manifests intact.

## 1. What a clean clone can rebuild without `data/`

Every layer after the frozen phases reads committed snapshots and committed outputs only:

```text
python run_all.py --stages growth,nontech,frontier,m6value,integration,cases
```

Since 2026-09-29 `run_all.py` **never downloads unless asked**: fetch is opt-in with
`--fetch` (`--no-fetch` is still accepted and is the same as the default). Naming the stage
explicitly, `--stages fetch`, also downloads.

> **Warning: `--fetch` overwrites `data/raw/` in place, and the live sources no longer return
> the September 2026 bytes.** Archive `data/raw/` (section 3, item 5) before ever using it.

Each of these layers has a deterministic-rebuild test that regenerates its outputs into a
temporary directory and compares them byte for byte with the manifest. `pytest` runs all of
them in a few minutes. In a clean clone, tests marked as needing `data/` (RQ1 estimation,
Phase 3 inputs) skip. **A green suite in a clean clone therefore does not verify RQ1 or
Phase 3;** run `pytest -rs` to see what skipped.

## 2. The frozen phases are protected, not rebuilt

RQ1 v1.0, Phase 3, Phase 4, Phase 5, Phase 6A and the Phase 6 preflight are frozen. Their
committed outputs are the thesis results.

- `src/qa/frozen_outputs.py` pins **183** files of those phases in
  `output/tables/frozen_outputs_pins.json`: their committed outputs, the hashed evidence CSVs
  they read, and their frozen code and input builders. A pin is the **git blob id** of the file
  (`git hash-object`), which is the same in every checkout whatever its line-ending setting; a
  plain sha256 of the working file failed in fresh clones with `core.autocrlf`. An untracked file
  inside a pinned folder is also reported.
- `run_all.py` runs the check at the end of every run, **even when a stage fails** (it sits in
  a `finally`), and fails on any drift.
- `run_all.py` **skips the frozen stages by default**. That covers the builders that write
  snapshots into the frozen phases' folders as well as the phases themselves. Rerunning them
  needs `--allow-frozen-rebuild`, and the pin check still runs afterwards. Expect it to report
  drift even when every table is identical: the rebuilt manifests record a new timestamp and
  commit. Restore them with `git checkout -- <manifest>` after checking that only those fields
  changed.
- The check needs `git` and the repository's `.git` directory; it cannot run on a zip or
  tarball export. Two gitignored convenience copies (`feasibility/design_level.csv`,
  `response/pathway_response_status.csv`) are not pinned; nothing reads them, every reader uses
  the committed `.gz`.
- Re-pinning needs `python -m src.qa.frozen_outputs --write --reason "..."`, and a frozen-phase
  revision must also be logged in `docs/REBUILD_DECISIONS.md`.
- The Phase 4 fetch is pinned to the frozen reference date, 2026-09-22 (week 2026-W39). The
  script's own default is today, which would have moved the week.

**Why this matters.** The live public sources (Akvakulturregisteret, BarentsWatch, NYTEK,
disease cases) will not return the September 2026 bytes again. Before these guards, a default
run with fetch would have re-estimated RQ1 and re-classified Phase 3 on different data, and a
guard that compares against its own regenerated manifest would have passed.

- **Site-case panels do not change silently.** `src/site_case/panels.py` (in the `build`
  stage) refuses to overwrite a committed site input whose bytes would change, so after a
  genuine data refresh `run_all.py` stops at that step. Check the diff, then run
  `python -m src.site_case.panels --site 10041 --overwrite` and rerun.

## 3. A full rebuild from raw

A byte-identical full rebuild needs all of the following.

1. **Environment.** Python 3.13.7 and the exact package set in
   `output/tables/rq1/environment_pip_freeze.txt`. `requirements.txt` gives lower bounds only.
   Byte identity of figures also depends on matplotlib 3.11.1 and the Segoe UI font (Windows).
2. **Credentials.** BarentsWatch client credentials in `.env`.
3. **Fetch.** Roughly 9–10 hours: envreportreg about 3 h, norkyst_sites about 4 h, the
   feasibility depth set about 2 h, and the rest minutes. Every long step resumes.
4. **Fetch-once sources**, whose URLs embed content hashes and change at republication:
   - `src/fetch/lonnsomhet.py`;
   - `src/fetch/smolt_census.py`;
   - `src/fetch/lonnsomhet_helelandet.py`.

   Each refuses bytes that differ from its recorded hash.
5. **An archive of the raw data.** Live re-fetches are not byte-stable, so byte reproduction
   needs the hash-listed raw files: about 200 MB of `data/raw/` (excluding the 3.6 GB legacy
   PreventLice set) and 232 MB of `data/interim/norkyst*`. The manifests and
   `data/raw/MANIFEST.csv` already list every hash.
   - **To do by the authors:** store a copy of `data/raw/` and `data/interim/norkyst*` in
     durable institutional storage (for example NHH OneDrive or a university archive), with
     the date and the hash list, and reference it in the thesis.
6. **Memory.** The machine used has 15.4 GB. Plan for 3–4 GB free and run one stage at a time.
   The heaviest steps are `phase3_site_inputs` (about 8 M NorKyst rows), `site_norkyst`,
   `site_depth` and the RQ1 Conley standard errors. A combined build run was killed by the
   operating system for low memory on 2026-09-29; no committed file was affected.

## 4. Known gaps (non-blocking)

- **RQ1 output pins.** The RQ1 estimation manifest pins inputs, not outputs. The frozen-output
  pins now cover the committed RQ1 tables. A re-estimation test covers only the M1 core
  coefficients and needs `data/`.
- **Rebuild tests missing.** There is no rebuild test for the Phase 3 classifier (the audit
  found it byte-deterministic), the Phase 4 flags or the Phase 5 snapshot builders.
- **Wrong instructions in frozen code.** Two messages in frozen Phase 3 figure code refer to a
  `--only` flag that does not exist (it is `--stages`). The code is frozen, so this is recorded
  here rather than edited.
- **Fetches with no consumer.** Several fetches in the (now opt-in) fetch stage feed nothing
  in the current framework: trafikklys history, rømming, miljøtilstand and
  produksjonsintensitet. `technology_flags.py` feeds only legacy scripts.
- **Legacy outputs sit beside current ones.** The legacy figures and tables in the root of
  `output/figures/` and `output/tables/sensitivity*.csv` are not thesis results
  (`docs/LEGACY.md`).
