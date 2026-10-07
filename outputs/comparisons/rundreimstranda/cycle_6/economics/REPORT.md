# Rundreimstranda, cycle 6: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | not_harvested | 74 | 0.00 | — | — | — | — |
| submerged | harvested | 72 | 1,702.06 | 69.46 | 9.43 | 51.98 | 94.52 |
| semi_closed | harvested | 72 | 1,802.55 | 77.13 | -3.85 | 41.21 | 86.27 |
| semi_closed_to_open | harvested | 73 | 1,692.81 | 74.68 | 0.54 | 42.83 | 85.11 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- |
| Base case | 69.46 | 77.13 | 74.68 |
| Discount rate 4% (Finance Ministry R-109) | 68.22 | 74.35 | 72.80 |
| Discount rate 10% | 70.72 | 80.12 | 76.65 |
| Semi-closed maintenance 5% | 69.46 | 80.04 | 75.71 |
| Semi-closed with 6 cages | 69.46 | 90.54 | 74.68 |
| Submerged extra investment 3.3 MNOK/cage | 71.01 | 77.13 | 74.68 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site rundreimstranda --cycle 6`.
