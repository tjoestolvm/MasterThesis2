# Naveide, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 76 | 1,538.90 | 72.95 | 3.15 | 41.52 | 79.88 |
| submerged | harvested | 72 | 1,689.10 | 69.79 | 8.80 | 51.02 | 93.24 |
| semi_closed | harvested | 71 | 1,815.90 | 76.75 | -3.17 | 42.25 | 87.67 |
| semi_closed_to_open | harvested | 76 | 1,586.66 | 77.80 | -4.42 | 35.13 | 74.69 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 72.95 | 69.79 | 76.75 | 77.80 |
| Discount rate 4% (Finance Ministry R-109) | 71.59 | 68.54 | 73.99 | 75.74 |
| Discount rate 10% | 74.33 | 71.08 | 79.70 | 79.96 |
| Semi-closed maintenance 5% | 72.95 | 69.79 | 79.63 | 78.90 |
| Semi-closed with 6 cages | 72.95 | 69.79 | 89.79 | 77.80 |
| Submerged extra investment 3.3 MNOK/cage | 72.95 | 71.36 | 76.75 | 77.80 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 5`.
