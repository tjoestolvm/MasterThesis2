# Kåholmen, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 79 | 511.43 | 1.85 | 0.00 | False | 75.75 | -0.38 | 12.34 | 25.05 |
| submerged | harvested | 76 | 539.36 | 2.03 | 0.00 | True | 73.74 | 0.68 | 14.12 | 27.56 |
| semi_closed | harvested | 76 | 571.84 | 2.08 | 0.00 | True | 89.33 | -8.17 | 6.08 | 20.33 |
| semi_closed_to_open | harvested | 58 | 698.18 | 1.86 | 0.00 | False | 81.96 | -4.76 | 12.35 | 29.45 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 75.75 | 73.74 | 89.33 | 81.96 |
| Discount rate 4% (Finance Ministry R-109) | 68.02 | 66.62 | 79.97 | 73.33 |
| Discount rate 10% | 80.56 | 78.17 | 95.29 | 87.39 |
| Submerged extra investment 3.3 MNOK/cage | 75.75 | 74.48 | 89.33 | 81.96 |
| Semi-closed unit 52 MNOK (manufacturer budget about 1,000 NOK/m3, Seafarming Systems Aquatraz C2) | 75.75 | 73.74 | 87.73 | 81.42 |
| Semi-closed unit 66.7 MNOK (Akvafuture final report 2020, Table 5-1: 6.38 MNOK per 6,000 m3, 2019 NOK x 133.6/110.8) | 75.75 | 73.74 | 91.98 | 82.86 |
| Red-area cut usable in closed units 16.94% in PO3 and PO4 (accumulated cuts; 2026 draft regulation, utilisation 83.06%) | 75.75 | 73.74 | 89.33 | 81.96 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, site_cost_share_per_unit, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.per_cage.submergence_extra.economic_life_years, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.mooring.investment_nok, semi_closed.per_cage.net.investment_nok, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 5`.
