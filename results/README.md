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
python run_sensitivity.py --workers 6         # economic sensitivity (needs cycles/ from run_all) -> simulation/economics/runs/
python run_assumption_sensitivity.py --workers 6 # main assumptions and prices -> simulation/runs/
python run_averages_check.py --workers 6      # pre-2024 fill-in check          -> simulation/runs/
python run_red_area.py --workers 6           # red-area scenario (needs cycles/) -> simulation/red_area_*.csv, runs/red_area.csv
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
| `tables/correlations.tex`, `data/correlations.csv` | Rank (Spearman) correlations between the outcomes and the characteristics in the estimation sample |
| `figures/effects_low_high.pdf`, `effect_curves.pdf`, `residual_map.pdf` | The same effects as figures; where sites treat more or less than predicted |
| `data/descriptives.csv`, `sample_flow.csv`, `site_residuals.csv` | Descriptives, sample flow, observed/predicted per site |
| `data/site_predictions.csv` | Expected treatment weeks per year at each site from its characteristics (used by `run_results.py`) |
| `data/prediction_parameters.csv` | Typical site and temperature coefficient, to express a burden as a temperature |

## simulation/ (Chapter 6)

`runs/` holds the raw model output (`run_all.py`: `summary.csv` one row per cycle and strategy,
`excluded.csv`, `implausible.csv` (run but not used: conventional harvest more than 10 weeks past observed fallowing), `cycles/<key>/` weekly details, not committed; `run_breakeven.py`:
`breakeven_runs.csv`, `breakeven_summary.csv`; `run_assumption_sensitivity.py`: `assumption_cases.csv`, `assumption_breakeven.csv`;
`run_averages_check.py`: `averages_check*.csv`).

`run_results.py` turns the runs into the results (and `results_report.pdf`: every table and figure below in one PDF). `cycle_results.csv` has one row per complete cycle
(every strategy reached harvest): site conditions under conventional production (temperature, treatment
weeks per year, R), the cost gap to conventional and the biological differences per strategy, the cost
gap by item, and EAV per strategy and price. `site_results.csv` is the same per site (mean over its
cycles) plus position, the Chapter 5 prediction, the break-even burden per strategy and the cheapest
system. `first_treatment_generations.csv` gives, per complete cycle, the louse generations (Hamre et al.
2019 molt rate at the conventional 1-15 m temperature) and weeks from stocking to the first week with a
reported treatment under conventional production; run_results.py prints the median.

Tables (`tables/`, bare `tabular`; the suggested caption is the comment on the first line) and figures
(`figures/`, PDF and PNG), in the order they answer the research questions:

| Result | File | Shows |
|---|---|---|
| Sample | `sample_by_area.tex` | Sites, cycles, stocking period and conditions by production area (Chapter 6) |
| Results by area | `results_by_area.tex` | Conventional days to harvest and cost by production area; share of sites above the area's break-even (Chapter 7) |
| One cycle | `cycle_accounts.tex`, `example_cycle`, `example_cycle_2` | Kjerringneset 2020 (area 4): cost per kg by item, profit at the price scenarios, biology; the cycle week by week (transfer and lice-free period marked for the staged strategies); `example_cycle_2` is a second site (Reirøklakken 2022, area 6), `EXAMPLE_CYCLES` in run_all.py |
| Comparison | `main_results.tex`, `gap_distribution` | A: cost gap, share of sites cheaper, treatment weeks, days, mortality; B: partial budget by item. Cumulative distribution of the site gap (Sub, SC) |
| Cheapest by region | `cheapest_by_region.tex` | Share of sites where conventional, submerged or semi-closed is cheapest, by region (groups of production areas) |
| Stability between cycles | `winner_transitions.tex`, `winner_stability.tex`, `winner_stability` (`winner_stability.csv`) | From one cycle to the next at the same site: which of conventional, submerged and semi-closed is cheapest next, given the cheapest now (table and flow diagram); share of sites with the same cheapest system in every cycle by region; extra cost in the next cycle of repeating the last cycle's cheapest system against always conventional (the CSV also has the site's best fixed system in hindsight) |
| Validation | `cycle_validation`, `cycle_validation_cheapest`, `cycle_validation_sub_sc`, `cycle_validation_post_smolt_open`, `cycle_validation_post_smolt_sub` (`cycle_validation.csv`, `cycle_validation_by_strategy.csv`) | Modelled weeks to harvest under conventional production against observed weeks from stocking to fallowing, per cycle, with the 10-week plausibility limit; cycles used and not used. `_cheapest`: the same points coloured by the most profitable strategy of the cycle, (a) lowest cost per kg, (b) highest EAV at 80 NOK/kg. The other three: the same for the six alternatives, two per figure (the limit is applied to conventional only) |
| Temperature by depth | `temperature_by_depth` (`temperature_by_week.csv`) | Mean temperature over the year at 1–15 m, 15–30 m and 35 m by region (weeks with fish of the compared cycles): why submerged and semi-closed production grow differently |
| Treatment season | `treatment_season`, `treatment_season_by_area` (`treatment_season.csv`, `treatment_season_by_area.csv`) | Share of active site-weeks with a reported treatment over the year by region, and by production area against all areas, 2020–2025 |
| Within and between areas | `area_gaps`, `area_gaps_post_smolt` (`area_variance.csv`) | Cost gap of submerged and semi-closed production (and, in the second figure, the four post-smolt strategies) by production area (boxes) and the share of the variance between the areas: how well the area predicts the choice |
| Mechanisms | `temperature_growth`, `burden_and_exposure` | Temperature → days to harvest → conventional cost; cost gap against treatment burden (binned) and against R |
| Site conditions (RQ1) | `site_regression.tex`, `decision_map`, `maps` | OLS of the gap on burden, temperature, R, latitude; cheapest system by burden × temperature; coast maps |
| Break-even and Chapter 5 | `breakeven.tex`, `breakeven`, `breakeven_example` | Break-even burden per strategy across sites; share of sites above it by reported and by predicted burden; national distribution |
| Choosing from public data (RQ1) | `decision_rules.tex` | How often rules on area, predicted burden or reported burden pick the cheapest system, and what they save |
| Price (RQ2) | `eav_by_price.tex` | EAV per strategy at 60/80/100 NOK/kg |

### simulation/economics/ (economic sensitivity analysis)

Everything from the sensitivity analysis (`config/economics/sensitivity.json`). `runs/` holds the raw output
of `run_sensitivity.py` (`sensitivity.csv`: LCOP per cycle, strategy and price-factor level, biology unchanged;
`sensitivity_switching.csv`: base gap, slope and switching value per cycle, investment factor and alternative;
`cost_components.csv`: present value of each detailed cost component per cycle and strategy). The case runs
are in `simulation/runs/assumption_*.csv` (`run_assumption_sensitivity.py`).
`run_results.py` writes the site-level data (`sensitivity_site_gaps.csv`, `sensitivity_site_breakeven.csv`,
`sensitivity_cases.csv`, `sensitivity_site_switching.csv`, `sensitivity_switching_summary.csv`,
`sensitivity_investment_burden.csv`), `tables/`, `figures/` and
`sensitivity_report.pdf` (all the tables and figures below in one PDF, readable without LaTeX; needs pdflatex):

| Result | File | Shows |
|---|---|---|
| Accounts | `strategy_accounts.tex` | The seven strategies side by side at 80 NOK/kg: revenue, every cost component (capital and maintenance split by installation, energy, labour split into base and extra staff) and the result, in NOK/kg with the cycle's present value in MNOK in brackets; output and EAV per year of site use (means across sites, so the components add up). From `runs/cost_components.csv` |
| Site ranking | `site_ranking`, `site_ranking.csv` | The 20 most and 20 least profitable sites at 80 NOK/kg with their cheapest strategy, against conventional production at the site; all sites in the CSV |
| Gain from switching | `switching_gain`, `switching_gain.csv` | The 50 sites that gain most per kg by replacing conventional production with their best alternative; all sites (also those where conventional is cheapest) in the CSV |
| Switch or stay | `switch_or_stay` | Sites that gain from leaving conventional production (any alternative cheaper, green) and those that do not (red): coast map and shares by region |
| Cases | `sensitivity_factors.tex` | The two main assumptions (Section 6.6), the discount rate and each cost at a low and a high value |
| Sensitivity (RQ2) | `sensitivity_cases.tex`, `sensitivity_cases_staged.tex`, `sensitivity_cases` | Per case, one at a time: share of sites where the strategy is cheaper than conventional and its median break-even burden (submerged and closed; the staged strategies in the second table) |
| Median gaps | `sensitivity_gaps.tex` | Median site cost gap per case and alternative (appendix) |
| Switching values | `switching_values.tex` | The closed-unit and submergence investment at which an alternative costs the same as conventional, for the sites where it is dearer |
| Investment × treatment burden | `investment_burden_map` | Share of sites where each closed strategy beats conventional, by closed investment (× base) and synthetic treatment weeks per year |

Strategy IDs: `conventional` (baseline), `submerged` (Sub), `semi_closed` (SC), and semi-closed nursery
then open or submerged grow-out with transfer at 1 or 2 kg: `sc_1kg_open`, `sc_2kg_open`,
`sc_1kg_submerged`, `sc_2kg_submerged`.
