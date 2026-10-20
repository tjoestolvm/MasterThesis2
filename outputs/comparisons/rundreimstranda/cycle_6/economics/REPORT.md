# Rundreimstranda, cycle 6: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | not_harvested | 74 | 0.00 | 0.00 | 0.00 | False | — | — | — | — |
| submerged | harvested | 72 | 1,677.37 | 2.28 | 0.00 | True | 79.24 | -7.12 | 34.81 | 76.74 |
| semi_closed | harvested | 72 | 1,802.55 | 2.29 | 0.00 | True | 86.68 | -21.05 | 24.00 | 69.06 |
| semi_closed_to_open | harvested | 50 | 2,471.50 | 2.18 | 0.00 | False | 81.82 | -16.60 | 44.23 | 105.06 |
| semi_closed_to_open_700g | harvested | 58 | 2,075.71 | 2.17 | 0.00 | False | 82.79 | -15.97 | 35.31 | 86.60 |
| semi_closed_to_open_1500g | harvested | 40 | 3,090.52 | 2.22 | 0.00 | False | 81.25 | -18.91 | 56.77 | 132.45 |
| semi_closed_to_open_2000g | harvested | 33 | 3,781.97 | 2.23 | 0.00 | False | 80.74 | -21.16 | 71.03 | 163.22 |
| semi_closed_to_submerged | harvested | 48 | 2,581.81 | 2.31 | 0.00 | True | 80.11 | -13.02 | 50.61 | 114.24 |
| semi_closed_to_submerged_700g | harvested | 56 | 2,200.92 | 2.28 | 0.00 | True | 80.77 | -12.57 | 41.88 | 96.34 |
| semi_closed_to_submerged_1500g | harvested | 39 | 3,201.97 | 2.30 | 0.00 | True | 80.03 | -15.78 | 62.68 | 141.13 |
| semi_closed_to_submerged_2000g | harvested | 33 | 3,872.13 | 2.26 | 0.00 | True | 80.01 | -18.90 | 75.49 | 169.87 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 79.24 | 86.68 | 81.82 | 82.79 | 81.25 | 80.74 | 80.11 | 80.77 | 80.03 | 80.01 |
| Discount rate 4% (Finance Ministry R-109) | 73.82 | 79.72 | 75.96 | 76.87 | 75.45 | 74.94 | 74.53 | 75.13 | 74.41 | 74.29 |
| Discount rate 10% | 84.67 | 93.80 | 87.72 | 88.73 | 87.08 | 86.57 | 85.73 | 86.44 | 85.68 | 85.76 |
| Semi-closed maintenance 5% | 79.24 | 89.59 | 82.30 | 83.18 | 81.85 | 81.43 | 80.59 | 81.15 | 80.63 | 80.69 |
| Semi-closed with 6 cages | 79.24 | 99.83 | 81.82 | 82.79 | 81.25 | 80.74 | 80.11 | 80.77 | 80.03 | 80.01 |
| Submerged extra investment 3.3 MNOK/cage | 80.82 | 86.68 | 81.82 | 82.79 | 81.25 | 80.74 | 81.13 | 81.96 | 80.84 | 80.67 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 6`.
