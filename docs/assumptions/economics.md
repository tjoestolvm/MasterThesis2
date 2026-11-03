# Economic evaluation

Economics is a separate layer and never changes the biology. Equations: Section 9 of the [Word specification](../Naveide_mathematical_model.docx). Code: `src/economics/` (`cashflows.py`, `metrics.py`, `parameters.py`, `sensitivity.py`, `regulation.py`).

## Workflow

`run_all.py` runs the biology for each cycle, writes the interface file (`src/scenarios/economic_input.py`: one row per strategy and week, physical quantities only) and prices it with `config/economics/shared.json`, `technologies.json` and `production_areas.json`. Results go to `outputs/all_cycles/summary.csv`; the sensitivity cases in `config/economics/sensitivity.json` go to `outputs/all_cycles/sensitivity.csv`.

## Metrics

- **Levelised production cost (LCOP), NOK per kg gutted**: present value of all costs over present value of gutted kilograms for one repeating cycle (stocking, production, fallow). Price-free; equals the break-even price. Reported in total and by cost category.
- **Equivalent annual value (EAV), MNOK per year**, at 75, 100 and 125 NOK/kg gutted (scenarios, not forecasts): one cycle's NPV as an annual amount over the site occupancy.
- MTB productivity (live tonnes harvested per tonne-year of standing biomass) and an unntaksvekst eligibility check (produksjonsområdeforskriften § 12) are reported alongside; neither is a cash flow.

## Parameters

Every value is `{"value", "unit", "source", "status"}` with status `literature`, `data`, `assumption`, `scenario` or `missing`; non-missing values need a source and the calculation refuses missing values. All prices are 2024 NOK (CPI: SSB table 03014). Values enter the files only after user approval. Full source strings are in the JSON files; the Word specification lists every value at build time.

| Parameter | Value | Status |
|---|---|---|
| Discount rate | 7.7% real (Mowi pre-tax WACC 10.9% less 3% inflation) | assumption |
| Live-to-gutted yield; live per round weight | 0.833; 1.067 (NS 9417:2023) | literature |
| Feed price | 19.73 NOK/kg | data |
| Smolt price | 26 NOK per 150 g smolt | assumption |
| Harvest incl. freight; insurance; other operating | 5.25; 0.29; 8.56 NOK/kg gutted | data |
| Treatment, per kg live treated | thermal 0.403, mechanical 0.283, hydrogen peroxide 0.544, freshwater 1.447, medicinal 0.403 (also in-feed and unidentified baths), non-medicinal average 0.509, synthetic average 0.488 (Walde et al. 2023, Table 2, indexed) | literature / data |
| Well-boat | 0.95 NOK per kg live moved, at the split (half the fish) and at the transfer (all fish) (Iversen et al. 2017) | literature |
| Preventive lice measures | 0.9 NOK/kg gutted from open-net production (cleaner fish and lice skirts, industry average) | literature |
| Labour | 1,070,965 NOK per FTE; base staffing 288 t round weight per FTE | data |
| Electricity | 1.15 NOK/kWh incl. grid rent and tax | data |
| MTB price | 262,000 NOK/t (2026 fixed price in 2024 NOK) | data |
| Fallow; nursery fallow | 10 weeks; 4 weeks | assumption / data |
| Site cost share per cohort of 400,000 fish | 2/3 (feed barge, workboats, site maintenance, semi-closed extra staff) | assumption |
| Feed barge; small workboat; large workboat share | 25.3; 0.57; 0.63 MNOK, 10 years (Bjørndal & Tusvik 2018) | literature |
| Conventional position | ring and mooring 2.85 (8 yr), net 0.62 (3 yr), equipment 0.33 (3 yr) MNOK | assumption |
| Submergence extra | 1.27 MNOK per position, 10 yr, on top of the conventional components (snorkel-cage figure; lower bound) | assumption |
| Semi-closed unit | 58.2 MNOK, 15 yr (C2 budget price 1,000 NOK/m3 x 60,000 m3); mooring and inner net assumed included (0) | literature / assumption |
| Maintenance | 5% of investment per year, all technologies and site | literature |
| Semi-closed energy; extra staff | 459,900 kWh per unit-year (fixed); +1 FTE per site | assumption / literature |
| Red-area capacity cut | 6% in PO3 (2026 colours), 0 elsewhere | data |

## Modelling choices

- Variable costs follow the biology: smolts at stocking; feed; treatments as treated biomass (weekly coverage x start-of-week biomass) times the highest price of the week's methods; harvest, insurance, other operating and preventive lice cost per kg gutted; well-boat per kg moved.
- Plant: 4 open or submerged positions, or one semi-closed unit, or one unit then 4 positions. Each component is annuitised over its own life without salvage value. Capital, maintenance and labour are paid in every week the cohort occupies a site, fallow included; energy only while fish are in the unit.
- Labour: base staffing follows output (harvest in round weight per year of occupancy / 288 t per FTE); extra staff per distinct technology, two thirds per cohort.
- Staged cohorts use two sites: the nursery from stocking through its 4-week fallow (its remaining time serves other cohorts) and the grow-out from transfer through harvest and the 10-week fallow. Output per year and EAV are per year of grow-out occupancy.
- Licensed capacity (MTB) is an opportunity cost: start-of-week standing biomass in production weeks x MTB price x discount rate. Fallow weeks are free, since the cap is shared across a holder's sites. In a red area, a qualifying closed unit (semi-closed, by assumption) uses the cut capacity of the licences behind its biomass, φ/(1-φ) of it, without MTB charge (lower bound).
- Preventive lice cost applies to open nets and submerged cages, not to semi-closed units; for staged cohorts, to the share of biomass gain made after transfer.
- Unntaksvekst: at most one medicinal and six non-medicinal treatment weeks per cohort, and adult female lice below 0.1 in weeks 13-39 with the regulation's tolerance. Lice proxy: observed counts for open nets, x s for submerged cages, 0 for semi-closed units. Unresolved methods count as medicinal (conservative). No value is attached.
- Unharvested strategies have no LCOP or EAV.

## Sensitivity (decision D16, 2026-11-03)

One at a time, from `config/economics/sensitivity.json` (economics only, biology unchanged): discount rate 4% and 10%; semi-closed unit at the realised Aquatraz cost per m3 (66.4 MNOK plus mooring 2.85 and net 0.62 MNOK); 200,000 fish per semi-closed unit (two units per cohort); semi-closed maintenance 2%; submergence extra 3.3 MNOK per position; red-area cut 16.94% in PO3 and PO4. The submerged removal exponent (0.25 and 1) changes the biology and is run by `run_removal_sensitivity.py`. Considered and left out: two-week nursery fallow, 5.5 kg harvest.

## Limitations

- Identical repeating cycles; zone-coordinated fallowing may prevent a shorter cycle from adding production.
- One discount rate, yield and price for all strategies; no quality or price differences.
- Added oxygen in the semi-closed unit, air supply for submerged cages and feed-barge energy are not costed.
- Extension weeks past observed fallowing are treatment-free, which favours slower strategies slightly.
