# Site-specific salmon production model

The thesis analysis has three stages. **Stage 1** ([stage1/](stage1/README.md)) is the national regression of lice-related burden under conventional farming on public site characteristics. **Stage 2** (this folder's `src/`, `config/` and `run_*.py`) is the simulation of production and cost by technology at selected sites. **Stage 3** (planned) links the two.

Current growth engine: **Skretting 2012 weight-by-temperature table**, publicly reproduced by Havbrukslare (NMBU). All technologies use the same engine. TGC remains only as a reference for converting treatment recovery penalties.

## Current analysis

Run `python run_harvest_comparison.py --site naveide --cycle 5` (or `--site kaholmen --cycle 4`/`5`).
Open [Naveide cycle 5](outputs/comparisons/naveide/cycle_5/REPORT.md), [Kåholmen cycle 4](outputs/comparisons/kaholmen/cycle_4/REPORT.md) or [Kåholmen cycle 5](outputs/comparisons/kaholmen/cycle_5/REPORT.md).
Sites are declared in `config/sites.json` (locality ID, Lusedata export, PreventLice profile, setup and provenance). Kåholmen uses the same comparison setup as Naveide with its registered 3,900 t MAB; PreventLice covers 2020-2025, so only cycles inside that period can be compared.
The run overwrites two tables and three charts, with full audit CSVs in `details/`. Check `run_manifest.json` for completion and input hashes.

Common cohort: 600,000 fish at 150 g, six growout cages. Conventional uses 1-15 m temperatures; submerged uses 15-30 m and removes alternate eligible treatment weeks; semi-closed uses 35 m and removes eligible lice treatments; semi-closed-to-open transfers at 1 kg from one additional nursery to the six open cages. Scenarios are configured in `config/scenarios/` and are shared by all sites.

Shared harvest rule: whole-cohort collection at the first fasting-adjusted weekly mean reaching 5 kg, three fasting days for the entire cohort, MAB 3,120 t. Weekly overshoot is retained. No upper-weight cutoff or vessel schedule is imposed. Failures retain fish rather than counting them as harvested. Equal fish numbers do not imply equal investment or facility use. Costs are not modelled.

## Kombo: post-smolt strategies and HTML economic report

This folder is a copy of Tjøstolv's model (2026-10-15) with Aksel's post-smolt strategies added: semi-closed nursery followed by open **or submerged** grow-out, at 700, 1,000, 1,500 and 2,000 g transfer weight (`config/scenarios/semi_closed_to_*.json`, `src/production_strategies/staged.py`). The four original strategies give identical results to Tjøstolv's runs. The Word specification has not been rebuilt for the new strategies.

After the biology and economics runs, `python run_economic_report.py` writes `outputs/economics/economic_report.html`: one page with location/cycle and salmon-price filters, weight, site-biomass and cumulative-cost charts, cost/revenue/profit summary, detailed cost table (NOK/kg with full cost) and time per phase. Hestholmen and Grasholman have no runs: their PreventLice profiles do not cover every strategy's depth band.

## Economic comparison

Run `python run_economic_comparison.py --site <site> --cycle <N>` after the biology run. It reads only `economic_input.csv` and the run manifest, and reports levelised production cost per kg gutted and equivalent annual value under price scenarios. Parameters live in `config/economics/` and are all still `missing`. See [economic assumptions](docs/assumptions/economics.md).

## Equations and assumptions

- [Current mathematical model with editable Word equations](docs/Naveide_mathematical_model.docx). Rebuild: `python docs/build_supervisor_model.py`.
- [Growth equations and source](docs/SKRETTING_GROWTH.md).
- [Treatment mortality](docs/TREATMENT_MORTALITY.md).
- [Technology assumptions](docs/assumptions/).

The table spans 30-5250 g and 1-20 C. Bilinear interpolation and seven daily percentage updates form each weekly step. Boundary holding is audited; `--table-boundaries error` rejects unsupported lookups. Source FCR columns are unused: configured FCR remains 1.25 as a provisional shared assumption pending verification of table FCR definitions and values. Treatment recovery is an explicit conversion assumption. Other biological coefficients and management rules are unchanged.

Full-cycle semi-closed background mortality is 2% over a 78-week reference; conventional/submerged use 10%. Retained treatment mortality is additional. Actual losses depend on production duration. These references do not guarantee identical realised losses at different harvest dates.

## Structure and verification

`src/aquaculture_model/` contains shared biology, constraints, harvest and validation; `src/production_strategies/` contains technology exposure and staged transfer; `src/scenarios/` runs and reports comparisons. Raw inputs are preserved under `data/`.

```powershell
python -m pip install -r requirements.txt
python run_harvest_comparison.py --cycle 5
python -m pytest -q
```

Optional diagnostics can be regenerated with `run_model.py`, `run_localities.py`, `run_growth_plausibility.py`, or `run_strategy_comparison.py`; all use the current engine. Historical defaults remain 690,000 fish/eight cages/150 g, separate from the comparison override. Unharvested historical replay continues to observed fallowing and records breaches; it is not a harvest plan.

No observed cohort weights, stocking counts or biomass series are available. Fallowing agreement is a plausibility check, not independent validation or a profitability ranking. Missing inputs, stocking uncertainty, treatment-recovery mapping and boundary assumptions remain limitations.

See [the documentation index](docs/README.md) for current specifications, evidence and historical copies.
