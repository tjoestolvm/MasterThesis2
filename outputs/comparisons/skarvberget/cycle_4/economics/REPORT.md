# Skarvberget, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 93 | 1,275.48 | 1.65 | 0.00 | False | 87.28 | -15.44 | 16.00 | 47.44 |
| submerged | harvested | 94 | 1,234.28 | 1.60 | 0.00 | True | 89.03 | -17.06 | 13.34 | 43.75 |
| semi_closed | harvested | 96 | 1,366.47 | 1.65 | 0.00 | True | 98.10 | -31.07 | 2.55 | 36.17 |
| semi_closed_to_open | harvested | 62 | 1,968.73 | 1.67 | 0.00 | False | 89.30 | -27.15 | 20.30 | 67.76 |
| semi_closed_to_open_700g | harvested | 66 | 1,821.99 | 1.67 | 0.00 | False | 89.35 | -25.31 | 18.78 | 62.87 |
| semi_closed_to_open_1500g | harvested | 55 | 2,216.57 | 1.67 | 0.00 | False | 88.95 | -29.71 | 23.54 | 76.80 |
| semi_closed_to_open_2000g | harvested | 48 | 2,564.17 | 1.67 | 0.00 | False | 88.82 | -33.91 | 27.43 | 88.76 |
| semi_closed_to_submerged | harvested | 62 | 1,933.81 | 1.62 | 0.00 | False | 90.59 | -29.07 | 17.54 | 64.15 |
| semi_closed_to_submerged_700g | harvested | 67 | 1,799.09 | 1.62 | 0.00 | False | 90.46 | -26.90 | 16.60 | 60.10 |
| semi_closed_to_submerged_1500g | harvested | 56 | 2,153.31 | 1.62 | 0.00 | False | 90.50 | -32.06 | 19.64 | 71.34 |
| semi_closed_to_submerged_2000g | harvested | 49 | 2,483.43 | 1.62 | 0.00 | False | 90.31 | -36.36 | 23.01 | 82.37 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 87.28 | 89.03 | 98.10 | 89.30 | 89.35 | 88.95 | 88.82 | 90.59 | 90.46 | 90.50 | 90.31 |
| Discount rate 4% (Finance Ministry R-109) | 79.72 | 81.16 | 88.29 | 81.47 | 81.52 | 81.09 | 80.94 | 82.46 | 82.34 | 82.35 | 82.14 |
| Discount rate 10% | 94.89 | 96.96 | 108.22 | 97.24 | 97.27 | 96.91 | 96.80 | 98.83 | 98.68 | 98.77 | 98.59 |
| Semi-closed maintenance 5% | 87.28 | 89.03 | 102.00 | 89.95 | 89.93 | 89.68 | 89.65 | 91.25 | 91.04 | 91.25 | 91.15 |
| Semi-closed with 6 cages | 87.28 | 89.03 | 115.76 | 89.30 | 89.35 | 88.95 | 88.82 | 90.59 | 90.46 | 90.50 | 90.31 |
| Submerged extra investment 3.3 MNOK/cage | 87.28 | 91.21 | 98.10 | 89.30 | 89.35 | 88.95 | 88.82 | 91.96 | 91.93 | 91.72 | 91.36 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 4`.
