# Chapter 5: lice burden under conventional farming

Which publicly observable site characteristics are associated with lice burden at conventional open-net
salmon sites? A national panel of Norwegian grow-out sites, 2021–2025: one row per site and year, two
outcomes (weeks with a reported lice treatment, and adult female lice per fish), estimated by Poisson
pseudo-maximum likelihood with year effects and standard errors clustered by geographic cell.
Estimation sample: 3,961 site-years at 895 conventional sites.

## Rerun

From this folder:

```powershell
python simple/prepare_data.py          # data/ -> simple/site_year.csv and ../results/regression/data/sample_flow.csv
Rscript simple/regression.R            # -> ../results/regression/ (tables/, figures/, data/)
python -m pytest
```

`regression.R` needs the R packages `fixest`, `ggplot2` and `MASS`. Its last section writes the expected
treatment weeks per year at each site (`data/site_predictions.csv`) and the parameters that express a
burden as a temperature; `../run_results.py` links them to the cost model's break-even burdens. Both
scripts are deterministic (fixed seed, single-threaded estimation).

## Data flow

| Step | Script | Writes |
|---|---|---|
| BarentsWatch lice and treatment reports 2021–25 (API, needs credentials) | `src/fetch/barentswatch.py` | `data/raw/barentswatch_*_YYYY.csv` |
| Aquaculture register, active and withdrawn sites | `src/fetch/akvakulturregisteret.py` | `data/raw/akvakulturregisteret*`, `data/processed/akvakultur_*.csv` |
| NYTEK installation certificates | `src/fetch/nytek.py` | `data/raw/nytek_certificates.json`, `data/processed/nytek_sites.csv` |
| Development licences | `src/fetch/development_licences.py` | `data/raw/development_licences/` |
| Cleaner fish stocked per site and month (Fiskeridirektoratet) | `src/fetch/rensefisk.py` | `data/raw/rensefisk_utsett_lokalitet.csv` |
| Salmon grow-out sites per year | `src/build/population_frame.py` | `data/processed/population_frame.csv` |
| NYTEK technology flags | `src/build/technology_flags.py` | `data/processed/technology_flags.csv` |
| Non-conventional sites (closed, semi-closed, submerged, development) with evidence tiers | `src/build/nonconventional_sites.py` | `data/processed/nonconventional_sites.csv` |
| NorKyst-800 at each site, 3 m, one day per ISO week (about 4 h) | `src/fetch/norkyst_sites.py` | `data/interim/norkyst/*.parquet` (not committed) |
| Site-year panel, sample flow | `simple/prepare_data.py` | `simple/site_year.csv`, `data/processed/norkyst_covariates.csv` |

Run fetch and build scripts from this folder as modules, e.g. `python -m src.fetch.barentswatch`.
BarentsWatch needs `BARENTSWATCH_CLIENT_ID` and `BARENTSWATCH_CLIENT_SECRET` in `.env` in this folder
(template `.env.example`; never commit `.env`). `data/raw` holds downloads exactly as received, with
SHA-256 hashes in `MANIFEST.csv` and a `.meta.json` per file. The NorKyst extracts are not committed;
their site-year means are (`data/processed/norkyst_covariates.csv`, full precision), and
`prepare_data.py` uses them when the extracts are absent, with identical results.

## Definitions in `prepare_data.py`

- Population: commercial salmon grow-out sites in the aquaculture register in the year (withdrawn sites
  until withdrawal); sites with only harvest cages are neighbours, not population.
- Weeks with fish: weeks where BarentsWatch does not flag the site as probably without fish.
- Treatment weeks: weeks with fish and at least one reported treatment record of any type.
- Temperature and salinity: NorKyst-800 at 3 m, mean over ISO weeks 1–40 of the year; current: mean
  speed at 3 m over 2021–2024.
- Neighbour density: sum over other registered grow-out sites with fish of exp(−0.618 d^0.568), d in km
  (Aldrin et al. 2013).
- Non-conventional sites (tiers 1–2 in `nonconventional_sites.csv`) are excluded from estimation but
  remain neighbours. Tier 3 (submersion capability, contradictory records) is kept and flagged.
- Cleaner fish (robustness check R3): any stocking at the site in the year.

`docs/evidence/` holds the hand-made list of development-project sites used by the non-conventional
screening; `docs/archive/` holds earlier specifications.
