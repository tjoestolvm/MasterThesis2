# Economic evaluation

Economics is a separate layer and never changes the biology. Equations: Section 9 of the [Word specification](../Naveide_mathematical_model.docx). Code: `src/economics/` (`cashflows.py`, `metrics.py`, `parameters.py`, `sensitivity.py`).

## Workflow

`run_all.py` runs the biology for each cycle, writes the interface file (`src/scenarios/economic_input.py`: one row per strategy and week, physical quantities only) and prices it with `config/economics/shared.json`, `technologies.json` and `production_areas.json`. Results go to `results/simulation/runs/summary.csv`; `run_sensitivity.py` reprices the saved economic input under the factors and scenarios in `config/economics/sensitivity.json` (`results/simulation/economics/runs/sensitivity.csv`, `sensitivity_switching.csv`; tables, figures and site-level data in `results/simulation/economics/`).

## Metrics

- **Levelised production cost (LCOP), NOK per kg round weight** (whole-fish equivalent, NS 9417:2023: 1 kg live = 1/1.067 kg round; the unit of Fiskeridirektoratet's profitability survey): present value of all costs over present value of round-weight kilograms for one repeating cycle (stocking, production, fallow). Price-free; equals the break-even price. Reported in total and by cost category (`lcop_nok_per_kg_round`, `lcop_<item>`), with `round_t_per_cycle`, `round_t_per_year` and `pv_round_kg`.
- **Equivalent annual value (EAV), MNOK per year**, at 60, 80 and 100 NOK/kg round (scenarios, not forecasts; the realised survey price 2021-25 was 57.4-73.5 in 2025 NOK, mean 66.8): one cycle's NPV as an annual amount over the site occupancy.
- MTB productivity (live tonnes harvested per tonne-year of standing biomass) is reported alongside; it is not a cash flow.

## Parameters

Every value is `{"value", "unit", "source", "status"}` with status `literature`, `data`, `assumption`, `scenario` or `missing`; non-missing values need a source and the calculation refuses missing values. All prices are 2025 NOK (CPI: SSB table 03014; values from earlier years re-indexed, e.g. 2024 to 2025 x 137.7/133.6). Every per-kg cost and price is per kg round weight, except treatment and well-boat costs (per kg live treated or moved). Main source: Fiskeridirektoratet, Lønnsomhetsundersøkelse for produksjon av laks og regnbueørret 2025 (publ. 29.10.2026). Values enter the files only after user approval. Full source strings are in the JSON files; the Word specification lists every value at build time.

| Parameter | Value | Status |
|---|---|---|
| Discount rate | 7.7% real (Mowi pre-tax WACC 10.9% less 3% inflation) | assumption |
| Live per round weight | 1.067 kg live per kg round (NS 9417:2023) | literature |
| Feed price | 19.33 NOK/kg feed (survey 2025, C.5.3) | data |
| Smolt price | 26.05 NOK per smolt (survey 2025, E.8.5: hatcheries selling only smolt under 250 g) | data |
| Harvest incl. freight; insurance; other operating | 4.83; 0.25 (survey 2025, E.1.6); 7.84 NOK/kg round ('annet' 2022 re-indexed plus the 2025 production fee, which is set per kg gutted and converted with 1.125) | data |
| Treatment, per kg live treated | thermal 0.415, mechanical 0.292, hydrogen peroxide 0.561, freshwater 1.491, medicinal 0.415 (also in-feed and unidentified baths), non-medicinal average 0.525, synthetic average 0.503 (Walde et al. 2023, Table 2, indexed) | literature / data |
| Well-boat | 0.98 NOK per kg live moved, at the split (half the fish) and at the transfer (all fish) (Iversen et al. 2017) | literature |
| Preventive lice measures | 0.87 NOK/kg round from open-net production (cleaner fish and lice skirts, industry average, recomputed from its components) | literature |
| Labour | 1,047,727 NOK per FTE (survey 2025, C.4.5); base staffing 348 t round weight per FTE (E.1.5) | data |
| Electricity | 1.183 NOK/kWh incl. grid rent and tax | data |
| MTB price | 270,000 NOK/t (2026 fixed price, taken as 2025 NOK without deflation) | data |
| Fallow; nursery fallow | 10 weeks; 4 weeks | assumption / data |
| Site cost share per cohort of 400,000 fish | 2/3 (feed barge, workboats, site maintenance, semi-closed extra staff) | assumption |
| Feed barge; small workboat; large workboat share | 26.1; 0.59; 0.65 MNOK, 10 years (Bjørndal & Tusvik 2018) | literature |
| Conventional position | ring and mooring 2.94 (8 yr), net 0.64 (3 yr), equipment 0.34 (3 yr) MNOK | assumption |
| Submergence extra | 1.31 MNOK per position, 10 yr, on top of the conventional components (snorkel-cage figure; lower bound) | assumption |
| Semi-closed unit | 60.0 MNOK, 15 yr (C2 budget price 1,000 NOK/m3 in 2025 x 60,000 m3); mooring and inner net assumed included (0) | literature / assumption |
| Maintenance | 5% of investment per year, all technologies and site | literature |
| Semi-closed energy; extra staff | 459,900 kWh per unit-year (fixed); +1 FTE per site | assumption / literature |
| Red-area cut capacity in the closed unit | base case 0; scenario: the holder's cut capacity in PO3-5 (register) | scenario |

## Modelling choices

- Variable costs follow the biology: smolts at stocking; feed; treatments as treated biomass (weekly coverage x start-of-week biomass) times the highest price of the week's methods; harvest, insurance, other operating and preventive lice cost per kg round weight; well-boat per kg live moved.
- Plant: 4 open or submerged positions, or one semi-closed unit, or one unit then 4 positions. Each component is annuitised over its own life without salvage value. Capital, maintenance and labour are paid in every week the cohort occupies a site, fallow included; energy only while fish are in the unit.
- Labour: base staffing follows output (harvest in round weight per year of occupancy / 348 t per FTE); extra staff per distinct technology, two thirds per cohort.
- Staged cohorts use two units at the same site (decision 2026-11-09: the nursery stands at the grow-out site, whose 35 m temperature it uses, and shares its feed barge and workboats): the nursery unit from stocking through its 4-week fallow (its remaining time serves other cohorts) and the grow-out cages from transfer through harvest and the 10-week fallow. Output per year and EAV are per year of grow-out occupancy.
- Licensed capacity (MTB) is an opportunity cost: start-of-week standing biomass in production weeks x MTB price x discount rate. Fallow weeks are free, since the cap is shared across a holder's sites. Red-area rule (revised 2026-12-08, user decision): capacity cut by the traffic-light system (§ 9) belongs to each licence, accumulates over the rounds and stays cut until the area is green (§§ 11, 13); it may be used only in closed units meeting § 15, within the biomass cap the licence belongs to (§ 14). Each week a qualifying unit (the closed unit and the closed nursery, by assumption) holds min(biomass, K) tonnes without MTB charge, where K is the cut capacity of the site's largest licence holder in its area (licence register, original minus current capacity; `holder_cut_capacity_t` in data/sites/cycles.csv, built by build_site_inputs.holder_cut_capacity from stage1/data/raw/fiskeridir_licences/). One legal entity, no joint caps between companies; the value of the first unit(s); the 2026 cut in PO3 is not yet in the register. Replaces the 2026-colour share (6% in PO3, licences behind the unit only). Base case and scenario (user decision 2026-12-08): the cut capacity in PO3-5 (about 29,000 t held by 51 holders) carries about 36 closed units at their median standing biomass, against 219 compared sites there, so it cannot be credited to every site. The base case therefore uses none (`red_area_cut_capacity_share` = 0, config/economics/production_areas.json; every strategy pays the full licence charge), and run_red_area.py reprices the compared cycles in PO3-5 with the full K as the red-area scenario (the holder's first closed unit).
- Preventive lice cost applies to open nets and submerged cages, not to semi-closed units; for staged cohorts, to the share of biomass gain made after transfer.
- Unharvested strategies have no LCOP or EAV.
- Benchmark: in round weight and 2025 NOK the conventional strategy can be compared item by item with the profitability survey 2025. Approximately, for a median conventional cycle: smolts 6.6 NOK/kg round (survey 6.63), labour 3.0 (3.01), feed about 27 (25.23; the model's feed covers the growth of fish that later die, and FCR 1.25 on live gain is 1.33 per kg round against the survey's economic feed factor 1.31), total without the licence opportunity cost about 59 (61.79). Exact values come from the run outputs.

## Sensitivity (rebuilt 2026-12-07, revised 2026-12-08)

`config/economics/sensitivity.json` holds the two main assumptions of the thesis (Section 6.6, A1 and A2), the real discount rate at 4% and 10%, and every cost at -20%/+20%. Every case is run one at a time, on the reported treatments (share of sites cheaper than conventional, median gap) and on the break-even sweep (break-even burden): `run_assumption_sensitivity.py`. Economic cases reprice the base biology; biological cases rerun only the strategies they concern, and the others keep their base result. `--variants base removal_high` simulates only the named variants and keeps the other cases' rows from the existing files.

| Case | Assumption | Base | Sensitivity value |
|---|---|---|---|
| Removal rule exponent | A1 | 0.5 | 0.25; 0.75 |
| Closed unit mortality | A2 | 2% over 78 weeks | 7.7%, as in open and submerged cages (no mortality advantage) |

| Factor | Low | High |
|---|---|---|
| Real discount rate (7.7%) | 4% | 10% |
| Feed price | -20% | +20% |
| Licence (MTB) price | -20% | +20% |
| Closed unit investment (70 MNOK) | -20% | +20% |
| Closed unit maintenance (5% of investment per year) | -20% | +20% |
| Submergence extra investment (1.31 MNOK per cage) | -20% | +20% |
| Open-net cage and site investment | -20% | +20% |

User decisions 2026-12-08: every cost at +-20% (the sourced feed and auction price extremes dropped), the discount rate at 4% and 10% without source labels, the removal exponent at 0.5 +- 0.25 as one test (exponent 1 dropped), the licence-at-zero case dropped (covered in part by the MTB price at +-20%), and the main assumptions renumbered so that the removal rule is A1 and the closed-unit mortality A2. The thesis gives no source for the sensitivity values. Switching values (`run_sensitivity.py`) are computed for the closed-unit investment and the submergence extra investment only. Dropped 2026-12-07, as they had no source: closed maintenance 2%/8%, closed investment -50%, open-net cage and site investment +-25%, treatment price x0.5/x3, the submergence values 0.8 and 3.4 MNOK, and the two combined scenarios; the realised Aquatraz cost case (79.8 MNOK + mooring + net) and the Atlantis submergence budget (3.99 MNOK per cage). Dropped 2026-12-08: one freshwater treatment of the closed unit against AGD. Not quantified: 400,000 fish per closed unit (A3) and growth through temperature only (A4).

Strategy accounts (`strategy_accounts.tex`): every cost component per kg and per cycle at 80 NOK/kg. Capital, maintenance and labour are split by installation (site, open-net cages, submergence equipment, semi-closed unit), energy and extra staff by removing one parameter group at a time in the ledger (`src/economics/components.py`; exact, the ledger is linear in them, and checked to add up to the ledger total).

Outputs (`run_results.py`): per case and alternative the share of sites cheaper than conventional, the median site gap and the median break-even burden (`sensitivity_cases.tex`, `sensitivity_cases_staged.tex`, `sensitivity_gaps.tex`, figure `sensitivity_cases`); the switching values (`switching_values.tex`); and, with the break-even sweep, the share of sites where each closed strategy beats conventional by investment multiplier and treatment burden (`investment_burden_map`; the investment enters linearly, and the closed unit's occupancy is the same at every burden).

## Limitations

- Identical repeating cycles; zone-coordinated fallowing may prevent a shorter cycle from adding production.
- One discount rate, yield and price for all strategies; no quality or price differences.
- Added oxygen in the semi-closed unit, air supply for submerged cages and feed-barge energy are not costed.
- Extension weeks past observed fallowing are treatment-free, which favours slower strategies slightly.
