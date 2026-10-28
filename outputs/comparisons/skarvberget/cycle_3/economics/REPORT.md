# Skarvberget, cycle 3: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 86 | 469.65 | 1.74 | 0.00 | False | 75.58 | -0.27 | 11.36 | 22.99 |
| submerged | harvested | 87 | 458.89 | 1.73 | 0.00 | False | 76.13 | -0.51 | 10.84 | 22.20 |
| semi_closed | harvested | 88 | 483.27 | 1.74 | 0.00 | True | 92.58 | -8.41 | 3.55 | 15.50 |
| semi_closed_to_open | harvested | 65 | 630.43 | 1.73 | 0.00 | False | 81.88 | -4.22 | 11.12 | 26.47 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 75.58 | 76.13 | 92.58 | 81.88 |
| Discount rate 4% (Finance Ministry R-109) | 68.66 | 69.11 | 83.41 | 74.09 |
| Discount rate 10% | 82.52 | 83.17 | 102.02 | 89.80 |
| Submerged extra investment 3.3 MNOK/cage | 75.58 | 77.10 | 92.58 | 81.88 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, site_cost_share_per_unit, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 3`.
