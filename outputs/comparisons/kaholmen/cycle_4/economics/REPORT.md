# Kåholmen, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 80 | 1,483.00 | 1.89 | 0.00 | False | 83.22 | -12.13 | 24.75 | 61.62 |
| submerged | harvested | 79 | 1,512.70 | 1.95 | 0.00 | True | 82.63 | -11.48 | 26.15 | 63.79 |
| semi_closed | harvested | 79 | 1,638.51 | 2.01 | 0.00 | True | 90.45 | -25.20 | 15.57 | 56.34 |
| semi_closed_to_open | harvested | 52 | 2,356.67 | 1.89 | 0.00 | False | 84.89 | -22.78 | 34.77 | 92.33 |
| semi_closed_to_open_700g | harvested | 63 | 1,947.36 | 1.86 | 0.00 | False | 85.12 | -19.36 | 28.47 | 76.31 |
| semi_closed_to_open_1500g | harvested | 44 | 2,825.65 | 1.86 | 0.00 | False | 85.18 | -27.92 | 40.64 | 109.20 |
| semi_closed_to_open_2000g | harvested | 38 | 3,258.09 | 1.86 | 0.00 | False | 85.10 | -31.80 | 46.95 | 125.70 |
| semi_closed_to_submerged | harvested | 51 | 2,404.38 | 1.95 | 0.00 | True | 84.12 | -21.44 | 37.31 | 96.07 |
| semi_closed_to_submerged_700g | harvested | 62 | 1,990.21 | 1.92 | 0.00 | True | 84.35 | -18.30 | 30.61 | 79.53 |
| semi_closed_to_submerged_1500g | harvested | 43 | 2,907.24 | 1.92 | 0.00 | True | 84.23 | -26.07 | 44.52 | 115.11 |
| semi_closed_to_submerged_2000g | harvested | 37 | 3,376.75 | 1.91 | 0.00 | True | 84.27 | -30.29 | 51.38 | 133.05 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open | semi_closed_to_open_700g | semi_closed_to_open_1500g | semi_closed_to_open_2000g | semi_closed_to_submerged | semi_closed_to_submerged_700g | semi_closed_to_submerged_1500g | semi_closed_to_submerged_2000g |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base case | 83.22 | 82.63 | 90.45 | 84.89 | 85.12 | 85.18 | 85.10 | 84.12 | 84.35 | 84.23 | 84.27 |
| Discount rate 4% (Finance Ministry R-109) | 76.76 | 76.29 | 82.54 | 78.14 | 78.30 | 78.28 | 78.15 | 77.53 | 77.69 | 77.50 | 77.51 |
| Discount rate 10% | 89.69 | 88.98 | 98.56 | 91.69 | 91.97 | 92.14 | 92.10 | 90.77 | 91.06 | 91.02 | 91.09 |
| Semi-closed maintenance 5% | 83.22 | 82.63 | 93.67 | 85.45 | 85.53 | 85.86 | 85.86 | 84.68 | 84.77 | 84.91 | 85.03 |
| Semi-closed with 6 cages | 83.22 | 82.63 | 105.00 | 84.89 | 85.12 | 85.18 | 85.10 | 84.12 | 84.35 | 84.23 | 84.27 |
| Submerged extra investment 3.3 MNOK/cage | 83.22 | 84.39 | 90.45 | 84.89 | 85.12 | 85.18 | 85.10 | 85.21 | 85.68 | 85.13 | 85.04 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, transfer_cost_nok_per_transfer, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 4`.
