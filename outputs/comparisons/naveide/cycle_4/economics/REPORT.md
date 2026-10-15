# Naveide, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 75 | 1,576.71 | 2.02 | 0.00 | False | 82.31 | -11.50 | 27.83 | 67.17 |
| submerged | harvested | 73 | 1,672.63 | 2.11 | 0.00 | False | 80.25 | -8.77 | 33.01 | 74.79 |
| semi_closed | harvested | 73 | 1,763.47 | 2.15 | 220.13 | True | 86.22 | -19.77 | 24.28 | 68.33 |
| semi_closed_to_open | harvested | 56 | 2,150.71 | 2.02 | 61.73 | False | 83.54 | -18.11 | 34.89 | 87.89 |
| semi_closed_to_open_700g | harvested | 62 | 1,969.70 | 2.01 | 43.73 | False | 83.59 | -16.72 | 31.95 | 80.61 |
| semi_closed_to_open_1500g | harvested | 44 | 2,811.72 | 2.02 | 101.33 | False | 82.68 | -21.16 | 47.69 | 116.54 |
| semi_closed_to_open_2000g | harvested | 36 | 3,466.31 | 2.02 | 130.13 | False | 82.39 | -24.97 | 59.47 | 143.91 |
| semi_closed_to_submerged | harvested | 54 | 2,269.26 | 2.13 | 61.73 | False | 81.49 | -14.53 | 41.47 | 97.47 |
| semi_closed_to_submerged_700g | harvested | 60 | 2,090.55 | 2.11 | 43.73 | False | 81.45 | -13.35 | 38.37 | 90.09 |
| semi_closed_to_submerged_1500g | harvested | 43 | 2,929.34 | 2.12 | 101.33 | False | 80.76 | -16.53 | 55.25 | 127.02 |
| semi_closed_to_submerged_2000g | harvested | 35 | 3,622.38 | 2.12 | 130.13 | False | 80.44 | -19.21 | 69.09 | 157.39 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 82.31 | 80.25 | 86.22 | 83.54 | 83.59 | 82.68 | 82.39 | 81.49 | 81.45 | 80.76 | 80.44 |
| Discount rate 4% (Finance Ministry R-109) | 76.27 | 74.44 | 79.63 | 77.48 | 77.45 | 76.75 | 76.53 | 75.69 | 75.57 | 75.06 | 74.82 |
| Discount rate 10% | 88.36 | 86.06 | 92.98 | 89.63 | 89.75 | 88.64 | 88.29 | 87.30 | 87.36 | 86.48 | 86.09 |
| Semi-closed maintenance 5% | 82.31 | 80.25 | 89.20 | 83.98 | 83.95 | 83.26 | 83.08 | 81.91 | 81.80 | 81.32 | 81.11 |
| Semi-closed with 6 cages | 82.31 | 80.25 | 99.67 | 83.54 | 83.59 | 82.68 | 82.39 | 81.49 | 81.45 | 80.76 | 80.44 |
| Submerged extra investment 3.3 MNOK/cage | 82.31 | 81.83 | 86.22 | 83.54 | 83.59 | 82.68 | 82.39 | 82.64 | 82.71 | 81.64 | 81.15 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 4`.
