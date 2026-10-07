# Stage 1: lice-related burden under conventional farming

Research question 1, first part: which publicly observable site characteristics are associated with lice-related burden under conventional open-net farming? A national panel of Norwegian salmon localities, 2021–2025 (4,196 locality-years, 946 localities), with two outcomes: weeks with recorded lice treatment per week with fish, and mean adult female lice per counted week. Stage 2 (the simulation, `../src`) turns burden into production and cost by technology; stage 3 (planned) will link the two.

## Run

From this folder, with the packages in `requirements.txt` installed:

```powershell
python run_stage1.py                  # build from data/raw, then estimate (no download)
python run_stage1.py --stages analysis
python -m pytest
```

`python run_stage1.py --fetch` re-downloads the public sources first. BarentsWatch needs `BARENTSWATCH_CLIENT_ID` and `BARENTSWATCH_CLIENT_SECRET` in a local `.env` (template: `.env.example`; never commit `.env`).

## Contents

| Folder | What |
|---|---|
| `src/fetch` | Downloads: BarentsWatch lice and treatments, Aquaculture Register, NYTEK, cleaner fish, environmental survey depths, NorKyst-800 |
| `src/build` | Population frame, site-week panel, site-year outcomes, neighbour geography, depth, NorKyst summaries, NYTEK technology flags |
| `src/analysis` | Pre-registered specification (`rq1_prespec.py`), estimation, robustness, figures |
| `docs` | Pre-registration, model specification, decisions, limitations, synthesis of results |
| `output` | Regression tables and figures |

## Data

`data/raw` holds the downloads exactly as received, with SHA-256 hashes in `MANIFEST.csv` and the `.meta.json` files. Two items are kept out of git: `data/interim/` (NorKyst-800 extracts, 120 MB, and the site-week panel) and `data/raw/envreportreg_reports.json` (51 MB). Both are re-created by the fetch and build stages; the processed tables built from them are committed. PreventLice (3.6 GB) is not stored here; `data/processed/preventlice_manifest.csv` is a committed input.

## Provenance

Moved on 2026-10-07 from the `Master_thesis` repository (commit `a4a79cb`, branch `thesis-v2-framework`), where it ran as phases 1–2 of `run_all.py`. The code was not changed. After the move, the rebuilt input tables were byte-identical to those recorded in the original estimation manifest, and every regression table (coefficients, Holm, robustness, diagnostics) was identical to the original run.

Planned revisions (to be logged as deviations from the pre-registration in `docs/PREREGISTRATION_RQ1.md`): exclude non-conventional production systems; spatially robust inference (Conley) as confirmatory; robustness to the 2024 "annen behandling" reporting change, latitude and cycle stage, and active-only neighbours.
