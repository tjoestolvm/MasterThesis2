# Kåholmen, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 80 | 1,483.00 | 1.89 | 0.00 | False | 83.22 | -12.13 | 24.75 | 61.62 |
| submerged | harvested | 79 | 1,512.63 | 1.95 | 0.00 | True | 82.91 | -11.90 | 25.73 | 63.37 |
| semi_closed | harvested | 79 | 1,638.51 | 2.01 | 0.00 | True | 90.58 | -25.40 | 15.37 | 56.13 |
| semi_closed_to_open | harvested | 52 | 2,356.67 | 1.89 | 0.00 | False | 84.89 | -22.78 | 34.77 | 92.33 |
| semi_closed_to_open_700g | harvested | 63 | 1,947.36 | 1.86 | 0.00 | False | 85.12 | -19.36 | 28.47 | 76.31 |
| semi_closed_to_open_1500g | harvested | 44 | 2,825.65 | 1.86 | 0.00 | False | 85.18 | -27.92 | 40.64 | 109.20 |
| semi_closed_to_open_2000g | harvested | 38 | 3,258.09 | 1.86 | 0.00 | False | 85.14 | -31.94 | 46.81 | 125.56 |
| semi_closed_to_submerged | harvested | 51 | 2,404.27 | 1.95 | 0.00 | True | 84.40 | -22.08 | 36.67 | 95.42 |
| semi_closed_to_submerged_700g | harvested | 62 | 1,990.12 | 1.92 | 0.00 | True | 84.63 | -18.83 | 30.08 | 78.99 |
| semi_closed_to_submerged_1500g | harvested | 43 | 2,907.11 | 1.92 | 0.00 | True | 84.50 | -26.83 | 43.76 | 114.34 |
| semi_closed_to_submerged_2000g | harvested | 37 | 3,376.60 | 1.91 | 0.00 | True | 84.32 | -30.46 | 51.21 | 132.88 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 83.22 | 82.91 | 90.58 | 84.89 | 85.12 | 85.18 | 85.14 | 84.40 | 84.63 | 84.50 | 84.32 |
| Discount rate 4% (Finance Ministry R-109) | 76.76 | 76.56 | 82.66 | 78.14 | 78.30 | 78.28 | 78.19 | 77.79 | 77.95 | 77.76 | 77.56 |
| Discount rate 10% | 89.69 | 89.27 | 98.69 | 91.69 | 91.97 | 92.14 | 92.14 | 91.05 | 91.34 | 91.29 | 91.14 |
| Semi-closed maintenance 5% | 83.22 | 82.91 | 93.79 | 85.45 | 85.53 | 85.86 | 85.91 | 84.96 | 85.04 | 85.18 | 85.08 |
| Semi-closed with 6 cages | 83.22 | 82.91 | 105.25 | 84.89 | 85.12 | 85.18 | 85.14 | 84.40 | 84.63 | 84.50 | 84.32 |
| Submerged extra investment 3.3 MNOK/cage | 83.22 | 84.67 | 90.58 | 84.89 | 85.12 | 85.18 | 85.14 | 85.48 | 85.95 | 85.40 | 85.09 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 4`.
