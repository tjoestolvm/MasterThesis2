# Site-specific salmon production model

The thesis analysis has three stages. **Stage 1** ([stage1/](stage1/README.md)) is the national regression of lice-related burden under conventional farming on public site characteristics. **Stage 2** (this folder's `src/`, `config/` and `run_*.py`) simulates production and cost by strategy for every selected production cycle. **Stage 3** links the two through the break-even treatment burden.

## What the model does

One cohort of 400,000 smolts (200 g) is grown at a real site over a real production cycle, with that site's PreventLice temperature by depth and its own reported treatments, under seven strategies:

| ID | Label | Strategy |
|---|---|---|
| `conventional` | Conventional | Open net, whole cycle (baseline) |
| `submerged` | Sub | Submerged cage (15-30 m), whole cycle |
| `semi_closed` | SC | Semi-closed unit (Aquatraz C2, 35 m intake), whole cycle |
| `sc_1kg_open`, `sc_2kg_open` | SC 1 kg → Open, SC 2 kg → Open | Semi-closed nursery, then open net |
| `sc_1kg_submerged`, `sc_2kg_submerged` | SC 1 kg → Sub, SC 2 kg → Sub | Semi-closed nursery, then submerged cage |

All strategies share one biological engine (Skretting SGR growth formula, Walde et al. 2023 treatment effects, constant background mortality, whole-cohort harvest at 5.0 kg). The submerged cage keeps a share `s = R^0.5` of the treatment weeks, with R the copepodid density at 15-19 m relative to 1-15 m; freshwater records are never removed, and of the removed weeks with an average (unknown non-medicinal) method a share f stays as a freshwater treatment. The semi-closed unit keeps no treatments. A separate economic layer prices each run: levelised production cost per kg round weight (LCOP; whole-fish equivalent, the unit of Fiskeridirektoratet's profitability survey) and equivalent annual value (EAV) at 60, 80 and 100 NOK/kg round, all in 2025 NOK.

The full specification, with every equation and parameter, is [docs/Naveide_mathematical_model.docx](docs/Naveide_mathematical_model.docx) (generated; rebuild with `python docs/build_supervisor_model.py`).

## Running

```powershell
python -m pip install -r requirements.txt
python build_site_inputs.py --preventlice-cache <folder>   # or --download
python run_all.py --workers 6
python run_breakeven.py --workers 6
python run_sensitivity.py --workers 6
python run_assumption_sensitivity.py --workers 6
python run_averages_check.py --workers 6
python run_red_area.py --workers 6
python run_results.py
python -m pytest -q
```

All generated results are under [results/](results/README.md): `regression/` (Chapter 5), `simulation/`
(Chapter 6: `runs/` raw model output, `site_results.csv`, `tables/`, `figures/`) and `background/`.

| Script | Reads | Writes |
|---|---|---|
| `build_site_inputs.py` | BarentsWatch lice and treatment files 2019-2025 (2019 only for the fallow before 2020 stockings), NYTEK certificates and the aquaculture register (MTB) (`stage1/data/raw/`), the Chapter 5 site population (`stage1/simple/site_year.csv`), PreventLice site files (fetched by `fetch_preventlice.py` into `data/PreventLice/`) | `data/sites/site_weeks.csv` (weekly rows per site), `data/sites/cycles.csv` (1,589 complete cycles stocked from 2020 at 737 conventional sites, with the source of each site's cage positions: NYTEK, MTB estimate or unknown), `data/sites/treatment_averages.json` (2024-25 averages used to fill pre-2024 records) |
| `run_all.py [--workers N] [--limit N]` | `data/sites/`, `data/PreventLice/`, `config/scenarios/`, `config/economics/` | `results/simulation/runs/summary.csv` (one row per cycle and strategy: biology, LCOP and cost items, EAV), `excluded.csv` (cycles that failed or where a strategy did not reach harvest), `implausible.csv` (run, but not used: conventional harvest more than 10 weeks past observed fallowing), `cycles/<site>_<date>/` (weekly results and economic input; not committed) |
| `run_breakeven.py [--workers N]` | as `run_all.py`, plus `excluded.csv` and `summary.csv` | `results/simulation/runs/breakeven_runs.csv` (LCOP per cycle, strategy and burden 0-30 treatment weeks per year), `breakeven_summary.csv` (break-even burden per cycle and strategy) |
| `run_sensitivity.py [--workers N] [--components-only]` | `results/simulation/runs/cycles/<key>/economic_input.csv` (from `run_all.py`), `config/economics/` | `results/simulation/economics/runs/sensitivity.csv` (LCOP per cycle, strategy and case: base and each price factor's low and high value) `sensitivity_switching.csv` (per cycle, investment factor and alternative: base gap, slope and switching value) and `cost_components.csv` (per cycle and strategy: present value of each detailed cost component, for the strategy accounts; `--components-only` writes only this file); economics only, biology unchanged. `run_results.py` writes its tables, figures and site-level data to `results/simulation/economics/` |
| `run_assumption_sensitivity.py [--workers N] [--limit N]` | as `run_breakeven.py`, plus `config/economics/sensitivity.json` | `results/simulation/runs/assumption_cases.csv` (LCOP per cycle, case and strategy on the reported treatments) and `assumption_breakeven.csv` (break-even burden per cycle, case and alternative): one alternative value per main assumption (economic or biological; biological cases rerun only the strategies they concern) and each price factor's low and high value, one at a time |
| `run_averages_check.py [--workers N]` | as `run_breakeven.py` | `results/simulation/runs/averages_check.csv` and `averages_check_summary.csv` (cycles stocked from 2024: detailed records against the same records in the pre-2024 format) |
| `run_results.py` | `results/simulation/runs/`, `results/regression/data/site_predictions.csv`, `stage1/simple/site_year.csv` | `results/simulation/cycle_results.csv`, `site_results.csv` (one row per site: the unit of analysis), the LaTeX tables in `tables/` and the figures in `figures/` (`src/results/`) |

Run `build_site_inputs.py` first, then `run_all.py`; the break-even, assumption-sensitivity and averages-check runs skip the cycles listed in `excluded.csv` and reuse `run_all.simulate` and `run_all.costs`. The model runs use a process pool. Each worker holds a site's PreventLice file and weekly results in memory, so `--workers` defaults to 6; lower it on a machine with little memory. `--limit N` in `run_all.py` runs the first N cycles for testing.

Other scripts: `fetch_preventlice.py` (PreventLice site files and `data/PreventLice/MANIFEST.csv`), `fetch_mattilsynet_driftsplaner.py` (planned fallow, basis for the 10-week fallow; `data/mattilsynet/`), `run_background_figures.py` (Chapter 2 cost figure from the profitability survey, 2008-2025 in 2025 NOK; `results/background/`), `run_examples.py` (a gallery of week-by-week cycle figures for inspection, not a thesis output; `results/simulation/examples/`).

## Documentation

- [Mathematical specification](docs/Naveide_mathematical_model.docx) (the reference; generated from `docs/build_supervisor_model.py`).
- [Growth and feed](docs/SKRETTING_GROWTH.md), [treatments](docs/TREATMENT_MORTALITY.md).
- [Assumptions by topic](docs/assumptions/): harvesting, submerged, semi-closed, staged, economics.
- Economic parameters with unit, source and status: `config/economics/*.json`. Sensitivity factors and scenarios: `config/economics/sensitivity.json`.

## Structure

`src/aquaculture_model/` holds the shared biology: `cohort.py` is the single engine (growth, deaths, splitting, capacity, harvest), with `growth.py`, `treatments.py`, `mortality.py`, `cycles.py` and `io.py`; `src/production_strategies/` the depth exposure, treatment removal and staged transfer of each technology; `src/scenarios/` the cycle loop, comparison table and biology → economics file; `src/economics/` the ledger, metrics and sensitivity cases; `src/results/` the site-level dataset (`sites.py`), decision rules (`decisions.py`), tables and figures (`tables.py`, `figures.py`, `style.py`). Raw inputs are preserved under `data/` and `stage1/data/raw/`.

## Limitations

No observed cohort weights, stocking numbers or biomass series are available; the first week with fish is the stocking proxy and observed fallowing is a plausibility check, not validation. Treatment histories are exogenous: there is no lice population model, and alternative strategies only remove reported treatments by fixed rules. Splitting and transfer add no mortality; oxygen is not modelled or costed. Results are conditional comparisons, not forecasts of site profitability.
