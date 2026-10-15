# Kåholmen, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 77 | 1,543.29 | 1.95 | 0.00 | False | 82.52 | -11.57 | 26.88 | 65.33 |
| submerged | harvested | 75 | 1,602.80 | 2.07 | 0.00 | True | 80.95 | -9.52 | 30.47 | 70.45 |
| semi_closed | harvested | 75 | 1,714.72 | 2.13 | 0.00 | True | 88.68 | -23.41 | 19.37 | 62.14 |
| semi_closed_to_open | harvested | 57 | 2,153.93 | 1.93 | 0.00 | False | 84.37 | -19.83 | 33.08 | 85.99 |
| semi_closed_to_open_700g | harvested | 63 | 1,931.65 | 1.93 | 0.00 | False | 84.42 | -17.95 | 29.68 | 77.32 |
| semi_closed_to_open_1500g | harvested | 47 | 2,637.43 | 1.93 | 0.00 | False | 84.33 | -24.03 | 40.33 | 104.70 |
| semi_closed_to_open_2000g | harvested | 38 | 3,284.33 | 1.93 | 0.00 | False | 84.31 | -29.66 | 50.03 | 129.73 |
| semi_closed_to_submerged | harvested | 55 | 2,265.90 | 2.05 | 0.00 | True | 82.53 | -16.78 | 38.95 | 94.68 |
| semi_closed_to_submerged_700g | harvested | 61 | 2,026.18 | 2.06 | 0.00 | True | 82.62 | -15.26 | 34.77 | 84.80 |
| semi_closed_to_submerged_1500g | harvested | 45 | 2,793.47 | 2.05 | 0.00 | True | 82.42 | -20.26 | 48.01 | 116.28 |
| semi_closed_to_submerged_2000g | harvested | 36 | 3,513.96 | 2.05 | 0.00 | True | 82.32 | -25.00 | 60.38 | 145.76 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 82.52 | 80.95 | 88.68 | 84.37 | 84.42 | 84.33 | 84.31 | 82.53 | 82.62 | 82.42 | 82.32 |
| Discount rate 4% (Finance Ministry R-109) | 76.25 | 75.00 | 81.22 | 77.78 | 77.86 | 77.70 | 77.64 | 76.28 | 76.40 | 76.14 | 76.02 |
| Discount rate 10% | 88.80 | 86.91 | 96.32 | 91.00 | 91.02 | 91.02 | 91.03 | 88.81 | 88.88 | 88.74 | 88.67 |
| Semi-closed maintenance 5% | 82.52 | 80.95 | 91.74 | 84.83 | 84.79 | 84.93 | 85.02 | 82.98 | 82.99 | 83.00 | 83.02 |
| Semi-closed with 6 cages | 82.52 | 80.95 | 102.54 | 84.37 | 84.42 | 84.33 | 84.31 | 82.53 | 82.62 | 82.42 | 82.32 |
| Submerged extra investment 3.3 MNOK/cage | 82.52 | 82.61 | 88.68 | 84.37 | 84.42 | 84.33 | 84.31 | 83.68 | 83.92 | 83.35 | 83.06 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 5`.
