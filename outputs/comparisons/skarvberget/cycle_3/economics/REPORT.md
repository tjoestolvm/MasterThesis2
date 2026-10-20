# Skarvberget, cycle 3: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 85 | 1,385.57 | 1.75 | 0.00 | False | 85.39 | -14.28 | 20.06 | 54.40 |
| submerged | harvested | 87 | 1,362.20 | 1.72 | 0.00 | True | 86.17 | -15.06 | 18.65 | 52.36 |
| semi_closed | harvested | 88 | 1,466.79 | 1.76 | 0.00 | True | 95.13 | -29.21 | 7.07 | 43.35 |
| semi_closed_to_open | harvested | 64 | 1,881.55 | 1.75 | 0.00 | False | 87.57 | -23.05 | 22.78 | 68.60 |
| semi_closed_to_open_700g | harvested | 70 | 1,732.92 | 1.73 | 0.00 | False | 87.66 | -21.43 | 20.89 | 63.20 |
| semi_closed_to_open_1500g | harvested | 54 | 2,278.30 | 1.76 | 0.00 | False | 86.51 | -25.42 | 29.78 | 84.99 |
| semi_closed_to_open_2000g | harvested | 42 | 2,974.32 | 1.76 | 0.00 | False | 86.32 | -32.38 | 39.14 | 110.66 |
| semi_closed_to_submerged | harvested | 64 | 1,882.59 | 1.73 | 0.00 | True | 88.04 | -23.92 | 21.93 | 67.78 |
| semi_closed_to_submerged_700g | harvested | 69 | 1,731.37 | 1.73 | 0.00 | True | 88.16 | -22.27 | 20.03 | 62.33 |
| semi_closed_to_submerged_1500g | harvested | 55 | 2,240.63 | 1.72 | 0.00 | False | 87.49 | -27.10 | 27.16 | 81.42 |
| semi_closed_to_submerged_2000g | harvested | 43 | 2,906.96 | 1.72 | 0.00 | False | 87.19 | -34.06 | 35.79 | 105.64 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 85.39 | 86.17 | 95.13 | 87.57 | 87.66 | 86.51 | 86.32 | 88.04 | 88.16 | 87.49 | 87.19 |
| Discount rate 4% (Finance Ministry R-109) | 78.35 | 78.92 | 86.04 | 80.16 | 80.21 | 79.16 | 78.93 | 80.51 | 80.66 | 79.94 | 79.62 |
| Discount rate 10% | 92.47 | 93.46 | 104.47 | 95.06 | 95.19 | 93.95 | 93.79 | 95.65 | 95.75 | 95.12 | 94.85 |
| Semi-closed maintenance 5% | 85.39 | 86.17 | 98.74 | 88.09 | 88.10 | 87.15 | 87.11 | 88.56 | 88.61 | 88.12 | 87.98 |
| Semi-closed with 6 cages | 85.39 | 86.17 | 111.48 | 87.57 | 87.66 | 86.51 | 86.32 | 88.04 | 88.16 | 87.49 | 87.19 |
| Submerged extra investment 3.3 MNOK/cage | 85.39 | 88.13 | 95.13 | 87.57 | 87.66 | 86.51 | 86.32 | 89.44 | 89.69 | 88.65 | 88.09 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 3`.
