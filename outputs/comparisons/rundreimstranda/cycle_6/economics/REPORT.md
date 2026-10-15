# Rundreimstranda, cycle 6: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | not_harvested | 74 | 0.00 | 0.00 | 0.00 | False | — | — | — | — |
| submerged | harvested | 72 | 1,702.06 | 2.28 | 0.00 | False | 79.33 | -7.36 | 35.18 | 77.73 |
| semi_closed | harvested | 72 | 1,802.55 | 2.29 | 0.00 | False | 86.94 | -21.52 | 23.54 | 68.59 |
| semi_closed_to_open | harvested | 50 | 2,471.50 | 2.18 | 0.00 | False | 81.91 | -16.82 | 44.01 | 104.84 |
| semi_closed_to_open_700g | harvested | 58 | 2,075.71 | 2.17 | 0.00 | False | 82.88 | -16.16 | 35.12 | 86.41 |
| semi_closed_to_open_1500g | harvested | 40 | 3,090.52 | 2.22 | 0.00 | False | 81.34 | -19.18 | 56.50 | 132.17 |
| semi_closed_to_open_2000g | harvested | 33 | 3,781.97 | 2.23 | 0.00 | False | 80.83 | -21.49 | 70.70 | 162.89 |
| semi_closed_to_submerged | harvested | 49 | 2,589.09 | 2.27 | 0.00 | False | 80.20 | -13.25 | 50.51 | 114.28 |
| semi_closed_to_submerged_700g | harvested | 56 | 2,233.32 | 2.27 | 0.00 | False | 80.38 | -11.88 | 43.37 | 98.62 |
| semi_closed_to_submerged_1500g | harvested | 40 | 3,195.93 | 2.27 | 0.00 | False | 80.11 | -16.00 | 62.26 | 140.52 |
| semi_closed_to_submerged_2000g | harvested | 33 | 3,872.13 | 2.26 | 0.00 | False | 80.09 | -19.23 | 75.16 | 169.54 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 79.33 | 86.94 | 81.91 | 82.88 | 81.34 | 80.83 | 80.20 | 80.38 | 80.11 | 80.09 |
| Discount rate 4% (Finance Ministry R-109) | 73.89 | 79.97 | 76.04 | 76.96 | 75.53 | 75.02 | 74.53 | 74.74 | 74.42 | 74.37 |
| Discount rate 10% | 84.76 | 94.07 | 87.81 | 88.83 | 87.17 | 86.67 | 85.89 | 86.04 | 85.84 | 85.85 |
| Semi-closed maintenance 5% | 79.33 | 89.85 | 82.39 | 83.27 | 81.94 | 81.52 | 80.66 | 80.75 | 80.70 | 80.77 |
| Semi-closed with 6 cages | 79.33 | 100.35 | 81.91 | 82.88 | 81.34 | 80.83 | 80.20 | 80.38 | 80.11 | 80.09 |
| Submerged extra investment 3.3 MNOK/cage | 80.88 | 86.94 | 81.91 | 82.88 | 81.34 | 80.83 | 81.20 | 81.55 | 80.92 | 80.76 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 6`.
