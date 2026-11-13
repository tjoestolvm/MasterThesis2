# Economic evaluation

Economics is a separate layer and never changes the biology. Equations: Section 9 of the [Word specification](../Naveide_mathematical_model.docx). Code: `src/economics/` (`cashflows.py`, `metrics.py`, `parameters.py`, `sensitivity.py`, `regulation.py`).

## Workflow

`run_all.py` runs the biology for each cycle, writes the interface file (`src/scenarios/economic_input.py`: one row per strategy and week, physical quantities only) and prices it with `config/economics/shared.json`, `technologies.json` and `production_areas.json`. Results go to `results/simulation/runs/summary.csv`; `run_sensitivity.py` reprices the saved economic input under the factors and scenarios in `config/economics/sensitivity.json` (`results/simulation/economics/runs/sensitivity.csv`, `sensitivity_switching.csv`; tables, figures and site-level data in `results/simulation/economics/`).

## Metrics

- **Levelised production cost (LCOP), NOK per kg round weight** (whole-fish equivalent, NS 9417:2023: 1 kg live = 1/1.067 kg round; the unit of Fiskeridirektoratet's profitability survey): present value of all costs over present value of round-weight kilograms for one repeating cycle (stocking, production, fallow). Price-free; equals the break-even price. Reported in total and by cost category (`lcop_nok_per_kg_round`, `lcop_<item>`), with `round_t_per_cycle`, `round_t_per_year` and `pv_round_kg`.
- **Equivalent annual value (EAV), MNOK per year**, at 60, 80 and 100 NOK/kg round (scenarios, not forecasts; the realised survey price 2021-25 was 57.4-73.5 in 2025 NOK, mean 66.8): one cycle's NPV as an annual amount over the site occupancy.
- MTB productivity (live tonnes harvested per tonne-year of standing biomass) and an unntaksvekst eligibility check (produksjonsområdeforskriften § 12) are reported alongside; neither is a cash flow.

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
| Electricity | 1.185 NOK/kWh incl. grid rent and tax | data |
| MTB price | 270,000 NOK/t (2026 fixed price, taken as 2025 NOK without deflation) | data |
| Fallow; nursery fallow | 10 weeks; 4 weeks | assumption / data |
| Site cost share per cohort of 400,000 fish | 2/3 (feed barge, workboats, site maintenance, semi-closed extra staff) | assumption |
| Feed barge; small workboat; large workboat share | 26.1; 0.59; 0.65 MNOK, 10 years (Bjørndal & Tusvik 2018) | literature |
| Conventional position | ring and mooring 2.94 (8 yr), net 0.64 (3 yr), equipment 0.34 (3 yr) MNOK | assumption |
| Submergence extra | 1.31 MNOK per position, 10 yr, on top of the conventional components (snorkel-cage figure; lower bound) | assumption |
| Semi-closed unit | 60.0 MNOK, 15 yr (C2 budget price 1,000 NOK/m3 in 2025 x 60,000 m3); mooring and inner net assumed included (0) | literature / assumption |
| Maintenance | 5% of investment per year, all technologies and site | literature |
| Semi-closed energy; extra staff | 459,900 kWh per unit-year (fixed); +1 FTE per site | assumption / literature |
| Red-area capacity cut | 6% in PO3 (2026 colours), 0 elsewhere | data |

## Modelling choices

- Variable costs follow the biology: smolts at stocking; feed; treatments as treated biomass (weekly coverage x start-of-week biomass) times the highest price of the week's methods; harvest, insurance, other operating and preventive lice cost per kg round weight; well-boat per kg live moved.
- Plant: 4 open or submerged positions, or one semi-closed unit, or one unit then 4 positions. Each component is annuitised over its own life without salvage value. Capital, maintenance and labour are paid in every week the cohort occupies a site, fallow included; energy only while fish are in the unit.
- Labour: base staffing follows output (harvest in round weight per year of occupancy / 348 t per FTE); extra staff per distinct technology, two thirds per cohort.
- Staged cohorts use two units at the same site (decision 2026-11-09: the nursery stands at the grow-out site, whose 35 m temperature it uses, and shares its feed barge and workboats): the nursery unit from stocking through its 4-week fallow (its remaining time serves other cohorts) and the grow-out cages from transfer through harvest and the 10-week fallow. Output per year and EAV are per year of grow-out occupancy.
- Licensed capacity (MTB) is an opportunity cost: start-of-week standing biomass in production weeks x MTB price x discount rate. Fallow weeks are free, since the cap is shared across a holder's sites. In a red area, a qualifying closed unit (semi-closed, by assumption) uses the cut capacity of the licences behind its biomass, φ/(1-φ) of it, without MTB charge (lower bound).
- Preventive lice cost applies to open nets and submerged cages, not to semi-closed units; for staged cohorts, to the share of biomass gain made after transfer.
- Unntaksvekst: at most one medicinal and six non-medicinal treatment weeks per cohort, and adult female lice below 0.1 in weeks 13-39 with the regulation's tolerance. Lice proxy: observed counts for open nets, x s for submerged cages, 0 for semi-closed units. Unresolved methods count as medicinal (conservative). No value is attached.
- Unharvested strategies have no LCOP or EAV.
- Benchmark: in round weight and 2025 NOK the conventional strategy can be compared item by item with the profitability survey 2025. Approximately, for a median conventional cycle: smolts 6.6 NOK/kg round (survey 6.63), labour 3.0 (3.01), feed about 27 (25.23; the model's feed covers the growth of fish that later die, and FCR 1.25 on live gain is 1.33 per kg round against the survey's economic feed factor 1.31), total without the licence opportunity cost about 59 (61.79). Exact values come from the run outputs.

## Sensitivity (rebuilt with the user 2026-11-09; replaces D16)

`run_sensitivity.py`, from `config/economics/sensitivity.json` (economics only, biology unchanged). A factor scales a group of parameters by one multiplier:

| Factor | Low | High |
|---|---|---|
| Real discount rate | 4% (R-109) | 10% |
| Semi-closed unit investment | -50% (scenario) | realised Aquatraz cost 68.4 MNOK + mooring 2.94 + net 0.64 |
| Semi-closed maintenance | 2% of investment | – |
| Submergence extra investment | – (base is a lower bound) | 3.4 MNOK per position |
| Open-net cage and site investment | -25% | +25% |
| Feed price | 15.40 NOK/kg (2020, 2025 NOK) | 20.78 NOK/kg (2023, 2025 NOK) |
| Price per lice treatment, all methods | x 0.5 | x 2 |
| Licence (MTB) price | 172,687 NOK/t (2022 auction) | 314,360 NOK/t (2024 auction) |

The treatment price multiplies every method's price, so the relative prices and each site's mix of methods are kept; the treatment's biological consequences (growth loss, mortality) are in the biology and are not repriced. Preventive lice measures (cleaner fish, skirts) are not scaled. The number of treatments is a biology input and is varied by `run_breakeven.py`.

Strategy accounts (`strategy_accounts.tex`): every cost component per kg and per cycle at 80 NOK/kg. Capital, maintenance and labour are split by installation (site, open-net cages, submergence equipment, semi-closed unit), energy and extra staff by removing one parameter group at a time in the ledger (`src/economics/components.py`; exact, the ledger is linear in them, and checked to add up to the ledger total).

Outputs: each factor's low and high value one at a time (tornado); two combined scenarios, favourable and unfavourable to semi-closed units; the switching value of each factor (the value at which an alternative costs the same as conventional; exact for the linear factors, interpolated on a 0-20% grid for the discount rate); and, with the break-even sweep, the share of sites where each semi-closed strategy beats conventional by investment multiplier and treatment burden (the investment enters linearly, and the semi-closed unit's occupancy is the same at every burden). Results by region. The submerged removal exponent (0.25 and 1) changes the biology and is run by `run_removal_sensitivity.py`. Dropped from the earlier case list: 200,000 fish per semi-closed unit and the 16.94% red-area cut.

## Limitations

- Identical repeating cycles; zone-coordinated fallowing may prevent a shorter cycle from adding production.
- One discount rate, yield and price for all strategies; no quality or price differences.
- Added oxygen in the semi-closed unit, air supply for submerged cages and feed-barge energy are not costed.
- Extension weeks past observed fallowing are treatment-free, which favours slower strategies slightly.
