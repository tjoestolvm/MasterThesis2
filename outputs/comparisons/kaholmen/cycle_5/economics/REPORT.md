# Kåholmen, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 78 | 1,531.91 | 1.90 | 0.00 | False | 82.78 | -11.87 | 26.27 | 64.41 |
| submerged | harvested | 76 | 1,627.26 | 2.04 | 0.00 | True | 80.70 | -9.24 | 31.33 | 71.89 |
| semi_closed | harvested | 75 | 1,712.26 | 2.13 | 0.00 | True | 88.74 | -23.47 | 19.24 | 61.95 |
| semi_closed_to_open | harvested | 58 | 2,113.42 | 1.88 | 0.00 | False | 84.71 | -20.14 | 31.74 | 83.62 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 82.78 | 80.70 | 88.74 | 84.71 |
| Discount rate 4% (Finance Ministry R-109) | 76.37 | 74.67 | 81.27 | 77.96 |
| Discount rate 10% | 89.20 | 86.73 | 96.39 | 91.50 |
| Semi-closed maintenance 5% | 82.78 | 80.70 | 91.81 | 85.16 |
| Semi-closed with 6 cages | 82.78 | 80.70 | 102.62 | 84.71 |
| Submerged extra investment 3.3 MNOK/cage | 82.78 | 82.33 | 88.74 | 84.71 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 5`.
