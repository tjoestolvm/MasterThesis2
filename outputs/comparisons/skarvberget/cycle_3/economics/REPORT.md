# Skarvberget, cycle 3: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 85 | 1,385.57 | 72.50 | 3.44 | 37.78 | 72.11 |
| submerged | harvested | 87 | 1,362.93 | 73.33 | 2.26 | 35.99 | 69.72 |
| semi_closed | harvested | 88 | 1,466.79 | 82.42 | -10.76 | 25.51 | 61.79 |
| semi_closed_to_open | harvested | 88 | 1,368.40 | 78.94 | -5.34 | 28.50 | 62.35 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 72.50 | 73.33 | 82.42 | 78.94 |
| Discount rate 4% (Finance Ministry R-109) | 70.97 | 71.68 | 78.82 | 76.51 |
| Discount rate 10% | 74.07 | 75.03 | 86.28 | 81.51 |
| Semi-closed maintenance 5% | 72.50 | 73.33 | 86.03 | 80.24 |
| Semi-closed with 6 cages | 72.50 | 73.33 | 98.90 | 78.94 |
| Submerged extra investment 3.3 MNOK/cage | 72.50 | 75.29 | 82.42 | 78.94 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 3`.
