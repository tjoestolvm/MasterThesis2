# Results

Everything here is generated; do not edit by hand. `regression/` is Chapter 5 (lice burden under
conventional farming), `simulation/` is Chapter 6 (production cost by strategy), `background/` is the
Chapter 2 cost figure. The unit of analysis in the simulation results is the **site**: a site keeps its
production system for many cycles, so each site's result is the mean over its complete cycles and every
site has the same weight.

## Rerun order

```powershell
python stage1/simple/prepare_data.py; Rscript stage1/simple/regression.R   # from stage1/: Chapter 5 -> regression/
python run_all.py --workers 6                 # every cycle, every strategy      -> simulation/runs/
python run_breakeven.py --workers 6           # synthetic treatment burdens     -> simulation/runs/
python run_removal_sensitivity.py --workers 6 # submerged removal exponent      -> simulation/runs/
python run_averages_check.py --workers 6      # pre-2024 fill-in check          -> simulation/runs/
python run_results.py                         # site dataset, tables, figures   -> simulation/
python run_background_figures.py              # Chapter 2                       -> background/
python run_examples.py                        # gallery of cycle figures by area and year -> simulation/examples/
```

## regression/ (Chapter 5, `stage1/simple/regression.R`)

| File | Content |
|---|---|
| `tables/rate_ratios.tex` | Main regression: rate ratios of treatment weeks and adult female lice per site characteristic |
| `tables/robustness.tex` | Robustness checks R1-R3 |
| `tables/low_high.tex` | Predicted burden at the 10th and 90th percentile of each characteristic |
| `figures/effects_low_high.pdf`, `effect_curves.pdf`, `residual_map.pdf` | The same effects as figures; where sites treat more or less than predicted |
| `data/descriptives.csv`, `sample_flow.csv`, `site_residuals.csv` | Descriptives, sample flow, observed/predicted per site |
| `data/site_predictions.csv` | Expected treatment weeks per year at each site from its characteristics (used by `run_results.py`) |
| `data/prediction_parameters.csv` | Typical site and temperature coefficient, to express a burden as a temperature |

## simulation/ (Chapter 6)

`runs/` holds the raw model output (`run_all.py`: `summary.csv` one row per cycle and strategy,
`sensitivity.csv`, `excluded.csv`, `implausible.csv` (run but not used: conventional harvest more than 10 weeks past observed fallowing), `cycles/<key>/` weekly details, not committed; `run_breakeven.py`:
`breakeven_runs.csv`, `breakeven_summary.csv`; `run_removal_sensitivity.py`: `removal_rule*.csv`;
`run_averages_check.py`: `averages_check*.csv`).

`run_results.py` turns the runs into the results. `cycle_results.csv` has one row per complete cycle
(every strategy reached harvest): site conditions under conventional production (temperature, treatment
weeks per year, R), the cost gap to conventional and the biological differences per strategy, the cost
gap by item, and EAV per strategy and price. `site_results.csv` is the same per site (mean over its
cycles) plus position, the Chapter 5 prediction, the break-even burden per strategy and the cheapest
system.

Tables (`tables/`, bare `tabular`; the suggested caption is the comment on the first line) and figures
(`figures/`, PDF and PNG), in the order they answer the research questions:

| Result | File | Shows |
|---|---|---|
| Sample | `sample_by_area.tex` | Sites, cycles, stocking period and conditions by production area (Chapter 6) |
| Results by area | `results_by_area.tex` | Conventional days to harvest and cost by production area; share of sites above the area's break-even (Chapter 7) |
| One cycle | `cycle_accounts.tex`, `example_cycle`, `example_cycle_2` | Naveide 2022: cost per kg by item, profit at the price scenarios, biology; the cycle week by week (transfer and lice-free period marked for the staged strategies); `example_cycle_2` is a second site (Reirøklakken 2022, area 6), `EXAMPLE_CYCLES` in run_all.py |
| Comparison | `main_results.tex`, `gap_distribution` | A: cost gap, share of sites cheaper, treatment weeks, days, mortality; B: partial budget by item. Cumulative distribution of the site gap (Sub, SC) |
| Cheapest by region | `cheapest_by_region.tex` | Share of sites where conventional, submerged or semi-closed is cheapest, by region (groups of production areas) |
| Mechanisms | `temperature_growth`, `burden_and_exposure` | Temperature → days to harvest → conventional cost; cost gap against treatment burden (binned) and against R |
| Site conditions (RQ1) | `site_regression.tex`, `decision_map`, `maps` | OLS of the gap on burden, temperature, R, latitude; cheapest system by burden × temperature; coast maps |
| Break-even and Chapter 5 | `breakeven.tex`, `breakeven`, `breakeven_example` | Break-even burden per strategy across sites; share of sites above it by reported and by predicted burden; national distribution |
| Choosing from public data (RQ1) | `decision_rules.tex` | How often rules on area, predicted burden or reported burden pick the cheapest system, and what they save |
| Price and robustness (RQ2) | `eav_by_price.tex`, `sensitivity.tex` | EAV per strategy at 60/80/100 NOK/kg; cost gap and cheapest-system shares under each sensitivity case |

Strategy IDs: `conventional` (baseline), `submerged` (Sub), `semi_closed` (SC), and semi-closed nursery
then open or submerged grow-out with transfer at 1 or 2 kg: `sc_1kg_open`, `sc_2kg_open`,
`sc_1kg_submerged`, `sc_2kg_submerged`.
