# Rundreimstranda, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 82 | 1,409.97 | 1.71 | 0.00 | False | 88.77 | -19.28 | 15.73 | 50.74 |
| submerged | harvested | 73 | 1,645.89 | 2.14 | 0.00 | True | 80.65 | -9.30 | 31.82 | 72.93 |
| semi_closed | harvested | 73 | 1,802.95 | 2.21 | 0.00 | True | 87.01 | -21.64 | 23.40 | 68.43 |
| semi_closed_to_open | harvested | 59 | 1,990.93 | 1.75 | 0.00 | False | 89.25 | -27.84 | 21.00 | 69.84 |
| semi_closed_to_open_700g | harvested | 67 | 1,745.68 | 1.72 | 0.00 | False | 90.01 | -25.78 | 17.15 | 60.08 |
| semi_closed_to_open_1500g | harvested | 48 | 2,478.94 | 1.78 | 0.00 | False | 88.46 | -32.59 | 27.95 | 88.49 |
| semi_closed_to_open_2000g | harvested | 39 | 3,076.78 | 1.79 | 0.00 | False | 88.21 | -39.47 | 35.24 | 109.94 |
| semi_closed_to_submerged | harvested | 53 | 2,371.84 | 2.13 | 0.00 | True | 81.85 | -16.00 | 42.42 | 100.83 |
| semi_closed_to_submerged_700g | harvested | 59 | 2,095.48 | 2.14 | 0.00 | True | 82.07 | -14.66 | 37.15 | 88.96 |
| semi_closed_to_submerged_1500g | harvested | 43 | 2,897.66 | 2.15 | 0.00 | True | 81.78 | -19.27 | 51.73 | 122.73 |
| semi_closed_to_submerged_2000g | harvested | 34 | 3,672.17 | 2.15 | 0.00 | True | 81.77 | -24.24 | 65.22 | 154.67 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 88.77 | 80.65 | 87.01 | 89.25 | 90.01 | 88.46 | 88.21 | 81.85 | 82.07 | 81.78 | 81.77 |
| Discount rate 4% (Finance Ministry R-109) | 81.60 | 74.90 | 79.88 | 82.00 | 82.63 | 81.33 | 81.05 | 75.84 | 76.09 | 75.79 | 75.75 |
| Discount rate 10% | 95.96 | 86.41 | 94.31 | 96.56 | 97.44 | 95.64 | 95.42 | 87.89 | 88.08 | 87.81 | 87.84 |
| Semi-closed maintenance 5% | 88.77 | 80.65 | 89.92 | 89.73 | 90.40 | 89.06 | 88.94 | 82.29 | 82.44 | 82.36 | 82.47 |
| Semi-closed with 6 cages | 88.77 | 80.65 | 100.17 | 89.25 | 90.01 | 88.46 | 88.21 | 81.85 | 82.07 | 81.78 | 81.77 |
| Submerged extra investment 3.3 MNOK/cage | 88.77 | 82.26 | 87.01 | 89.25 | 90.01 | 88.46 | 88.21 | 82.95 | 83.33 | 82.68 | 82.48 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 5`.
