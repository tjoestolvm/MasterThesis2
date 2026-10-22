# Naveide, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 77 | 1,558.17 | 1.92 | 0.00 | False | 82.87 | -12.22 | 26.60 | 65.42 |
| submerged | harvested | 73 | 1,666.22 | 2.09 | 0.00 | False | 80.30 | -8.83 | 32.79 | 74.41 |
| semi_closed | harvested | 74 | 1,780.70 | 2.12 | 223.74 | True | 86.14 | -19.81 | 24.64 | 69.09 |
| semi_closed_to_open | harvested | 58 | 2,089.80 | 1.93 | 61.74 | False | 84.22 | -18.97 | 32.46 | 83.90 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 82.87 | 80.30 | 86.14 | 84.22 |
| Discount rate 4% (Finance Ministry R-109) | 76.53 | 74.44 | 79.47 | 77.86 |
| Discount rate 10% | 89.22 | 86.17 | 92.97 | 90.61 |
| Semi-closed maintenance 5% | 82.87 | 80.30 | 89.09 | 84.65 |
| Semi-closed with 6 cages | 82.87 | 80.30 | 99.47 | 84.22 |
| Submerged extra investment 3.3 MNOK/cage | 82.87 | 81.90 | 86.14 | 84.22 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 4`.
