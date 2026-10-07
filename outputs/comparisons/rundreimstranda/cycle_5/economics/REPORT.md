# Rundreimstranda, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 82 | 1,409.97 | 75.60 | -0.84 | 34.17 | 69.18 |
| submerged | harvested | 76 | 1,569.30 | 72.90 | 3.28 | 42.40 | 81.53 |
| semi_closed | harvested | 75 | 1,677.24 | 80.02 | -8.40 | 33.44 | 75.28 |
| semi_closed_to_open | harvested | 80 | 1,468.31 | 80.32 | -7.76 | 28.75 | 65.25 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 75.60 | 72.90 | 80.02 | 80.32 |
| Discount rate 4% (Finance Ministry R-109) | 74.06 | 71.50 | 76.97 | 78.06 |
| Discount rate 10% | 77.18 | 74.35 | 83.28 | 82.69 |
| Semi-closed maintenance 5% | 75.60 | 72.90 | 83.15 | 81.51 |
| Semi-closed with 6 cages | 75.60 | 72.90 | 95.02 | 80.32 |
| Submerged extra investment 3.3 MNOK/cage | 75.60 | 74.60 | 80.02 | 80.32 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 5`.
