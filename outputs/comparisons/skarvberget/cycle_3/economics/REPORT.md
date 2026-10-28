# Skarvberget, cycle 3: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 86 | 469.65 | 1.74 | 0.00 | False | 76.87 | -0.87 | 10.75 | 22.37 |
| submerged | harvested | 87 | 458.89 | 1.73 | 0.00 | False | 77.56 | -1.16 | 10.18 | 21.53 |
| semi_closed | harvested | 88 | 483.27 | 1.74 | 0.00 | True | 96.59 | -10.31 | 1.63 | 13.57 |
| semi_closed_to_open | harvested | 65 | 630.43 | 1.73 | 0.00 | False | 84.09 | -5.56 | 9.74 | 25.04 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 76.87 | 77.56 | 96.59 | 84.09 |
| Discount rate 4% (Finance Ministry R-109) | 68.53 | 69.09 | 85.25 | 74.58 |
| Discount rate 10% | 82.08 | 82.86 | 103.85 | 90.10 |
| Submerged extra investment 3.3 MNOK/cage | 76.87 | 78.44 | 96.59 | 84.09 |
| Semi-closed unit 52 MNOK (manufacturer budget about 1,000 NOK/m3, Seafarming Systems Aquatraz C2) | 76.87 | 77.56 | 94.68 | 83.48 |
| Semi-closed unit 66.7 MNOK (Akvafuture final report 2020, Table 5-1: 6.38 MNOK per 6,000 m3, 2019 NOK x 133.6/110.8) | 76.87 | 77.56 | 99.75 | 85.10 |
| Red-area cut usable in closed units 16.94% in PO3 and PO4 (accumulated cuts; 2026 draft regulation, utilisation 83.06%) | 76.87 | 77.56 | 96.59 | 84.09 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, site_cost_share_per_unit, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.per_cage.submergence_extra.economic_life_years, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.mooring.investment_nok, semi_closed.per_cage.net.investment_nok, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 3`.
