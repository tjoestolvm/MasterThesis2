# Rundreimstranda, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 82 | 1,409.97 | 1.71 | 0.00 | False | 88.77 | -19.28 | 15.73 | 50.74 |
| submerged | harvested | 76 | 1,569.30 | 1.95 | 0.00 | False | 84.47 | -14.82 | 24.30 | 63.43 |
| semi_closed | harvested | 75 | 1,677.24 | 2.02 | 0.00 | False | 91.15 | -27.03 | 14.81 | 56.65 |
| semi_closed_to_open | harvested | 59 | 1,990.93 | 1.75 | 0.00 | False | 89.37 | -28.08 | 20.76 | 69.60 |
| semi_closed_to_open_700g | harvested | 67 | 1,745.68 | 1.72 | 0.00 | False | 90.11 | -25.95 | 16.99 | 59.92 |
| semi_closed_to_open_1500g | harvested | 48 | 2,478.94 | 1.78 | 0.00 | False | 88.58 | -32.88 | 27.66 | 88.20 |
| semi_closed_to_open_2000g | harvested | 39 | 3,076.78 | 1.79 | 0.00 | False | 88.33 | -39.82 | 34.89 | 109.59 |
| semi_closed_to_submerged | harvested | 55 | 2,201.57 | 1.96 | 0.00 | False | 85.48 | -22.70 | 31.45 | 85.60 |
| semi_closed_to_submerged_700g | harvested | 62 | 1,976.74 | 1.95 | 0.00 | False | 85.53 | -20.55 | 28.23 | 77.00 |
| semi_closed_to_submerged_1500g | harvested | 46 | 2,688.84 | 1.95 | 0.00 | False | 85.12 | -26.61 | 39.15 | 104.90 |
| semi_closed_to_submerged_2000g | harvested | 37 | 3,349.62 | 1.95 | 0.00 | False | 85.10 | -32.91 | 48.53 | 129.96 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 88.77 | 84.47 | 91.15 | 89.37 | 90.11 | 88.58 | 88.33 | 85.48 | 85.53 | 85.12 | 85.10 |
| Discount rate 4% (Finance Ministry R-109) | 81.60 | 78.13 | 83.35 | 82.11 | 82.73 | 81.45 | 81.17 | 78.94 | 78.98 | 78.55 | 78.50 |
| Discount rate 10% | 95.96 | 90.82 | 99.13 | 96.68 | 97.54 | 95.76 | 95.54 | 92.06 | 92.12 | 91.73 | 91.75 |
| Semi-closed maintenance 5% | 88.77 | 84.47 | 94.28 | 89.85 | 90.50 | 89.18 | 89.06 | 85.94 | 85.90 | 85.70 | 85.81 |
| Semi-closed with 6 cages | 88.77 | 84.47 | 106.15 | 89.37 | 90.11 | 88.58 | 88.33 | 85.48 | 85.53 | 85.12 | 85.10 |
| Submerged extra investment 3.3 MNOK/cage | 88.77 | 86.16 | 91.15 | 89.37 | 90.11 | 88.58 | 88.33 | 86.67 | 86.86 | 86.09 | 85.88 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 5`.
