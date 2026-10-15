# Naveide, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 76 | 1,538.90 | 1.90 | 0.00 | False | 84.79 | -15.03 | 23.34 | 61.70 |
| submerged | harvested | 72 | 1,689.10 | 2.15 | 0.00 | False | 80.23 | -8.82 | 33.40 | 75.62 |
| semi_closed | harvested | 71 | 1,815.90 | 2.28 | 212.86 | True | 84.98 | -18.12 | 27.30 | 72.72 |
| semi_closed_to_open | harvested | 56 | 2,153.33 | 1.90 | 65.26 | False | 85.67 | -22.61 | 30.39 | 83.39 |
| semi_closed_to_open_700g | harvested | 61 | 1,954.83 | 1.90 | 47.26 | False | 85.93 | -21.10 | 27.17 | 75.43 |
| semi_closed_to_open_1500g | harvested | 46 | 2,650.31 | 1.91 | 97.66 | False | 84.87 | -25.61 | 39.29 | 104.18 |
| semi_closed_to_open_2000g | harvested | 37 | 3,314.07 | 1.91 | 130.06 | False | 84.45 | -30.50 | 50.18 | 130.86 |
| semi_closed_to_submerged | harvested | 52 | 2,358.87 | 2.17 | 65.26 | False | 81.36 | -14.82 | 43.39 | 101.60 |
| semi_closed_to_submerged_700g | harvested | 58 | 2,159.65 | 2.15 | 47.26 | False | 81.38 | -13.63 | 39.80 | 93.23 |
| semi_closed_to_submerged_1500g | harvested | 43 | 2,921.48 | 2.16 | 97.66 | False | 80.58 | -16.01 | 55.67 | 127.35 |
| semi_closed_to_submerged_2000g | harvested | 34 | 3,705.80 | 2.16 | 130.06 | False | 80.31 | -19.18 | 71.21 | 161.60 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 84.79 | 80.23 | 84.98 | 85.67 | 85.93 | 84.87 | 84.45 | 81.36 | 81.38 | 80.58 | 80.31 |
| Discount rate 4% (Finance Ministry R-109) | 78.39 | 74.53 | 78.72 | 79.24 | 79.47 | 78.59 | 78.25 | 75.69 | 75.62 | 75.00 | 74.80 |
| Discount rate 10% | 91.20 | 85.93 | 91.39 | 92.12 | 92.41 | 91.17 | 90.68 | 87.06 | 87.16 | 86.19 | 85.84 |
| Semi-closed maintenance 5% | 84.79 | 80.23 | 87.86 | 86.11 | 86.31 | 85.44 | 85.15 | 81.80 | 81.74 | 81.14 | 80.98 |
| Semi-closed with 6 cages | 84.79 | 80.23 | 98.02 | 85.67 | 85.93 | 84.87 | 84.45 | 81.36 | 81.38 | 80.58 | 80.31 |
| Submerged extra investment 3.3 MNOK/cage | 84.79 | 81.79 | 84.98 | 85.67 | 85.93 | 84.87 | 84.45 | 82.47 | 82.59 | 81.47 | 81.00 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 5`.
