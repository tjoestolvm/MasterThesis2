# Skarvberget, cycle 3: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 85 | 1,385.57 | 1.75 | 0.00 | False | 85.39 | -14.28 | 20.06 | 54.40 |
| submerged | harvested | 87 | 1,362.93 | 1.72 | 0.00 | False | 86.45 | -15.45 | 18.28 | 52.01 |
| semi_closed | harvested | 88 | 1,466.79 | 1.76 | 0.00 | True | 95.26 | -29.40 | 6.88 | 43.15 |
| semi_closed_to_open | harvested | 64 | 1,881.55 | 1.75 | 0.00 | False | 87.62 | -23.14 | 22.69 | 68.52 |
| semi_closed_to_open_700g | harvested | 70 | 1,732.92 | 1.73 | 0.00 | False | 87.71 | -21.51 | 20.81 | 63.12 |
| semi_closed_to_open_1500g | harvested | 54 | 2,278.30 | 1.76 | 0.00 | False | 86.56 | -25.53 | 29.68 | 84.89 |
| semi_closed_to_open_2000g | harvested | 42 | 2,974.32 | 1.76 | 0.00 | False | 86.36 | -32.50 | 39.01 | 110.53 |
| semi_closed_to_submerged | harvested | 64 | 1,883.62 | 1.73 | 0.00 | False | 88.08 | -24.01 | 21.87 | 67.75 |
| semi_closed_to_submerged_700g | harvested | 69 | 1,732.33 | 1.73 | 0.00 | False | 88.20 | -22.35 | 19.97 | 62.30 |
| semi_closed_to_submerged_1500g | harvested | 55 | 2,240.63 | 1.72 | 0.00 | False | 87.53 | -27.20 | 27.06 | 81.32 |
| semi_closed_to_submerged_2000g | harvested | 43 | 2,906.96 | 1.72 | 0.00 | False | 87.24 | -34.19 | 35.66 | 105.51 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 85.39 | 86.45 | 95.26 | 87.62 | 87.71 | 86.56 | 86.36 | 88.08 | 88.20 | 87.53 | 87.24 |
| Discount rate 4% (Finance Ministry R-109) | 78.35 | 79.19 | 86.17 | 80.21 | 80.25 | 79.20 | 78.97 | 80.55 | 80.69 | 79.98 | 79.67 |
| Discount rate 10% | 92.47 | 93.75 | 104.61 | 95.11 | 95.24 | 94.00 | 93.84 | 95.69 | 95.79 | 95.17 | 94.90 |
| Semi-closed maintenance 5% | 85.39 | 86.45 | 98.87 | 88.14 | 88.15 | 87.19 | 87.16 | 88.60 | 88.65 | 88.17 | 88.03 |
| Semi-closed with 6 cages | 85.39 | 86.45 | 111.75 | 87.62 | 87.71 | 86.56 | 86.36 | 88.08 | 88.20 | 87.53 | 87.24 |
| Submerged extra investment 3.3 MNOK/cage | 85.39 | 88.41 | 95.26 | 87.62 | 87.71 | 86.56 | 86.36 | 89.48 | 89.73 | 88.70 | 88.13 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 3`.
