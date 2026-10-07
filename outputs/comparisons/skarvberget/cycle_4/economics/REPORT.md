# Skarvberget, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 93 | 1,275.48 | 73.52 | 1.86 | 33.30 | 64.74 |
| submerged | harvested | 94 | 1,234.28 | 74.91 | 0.11 | 30.51 | 60.92 |
| semi_closed | harvested | 96 | 1,366.47 | 84.40 | -12.64 | 20.98 | 54.60 |
| semi_closed_to_open | harvested | 95 | 1,286.86 | 80.26 | -6.67 | 25.01 | 56.69 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 73.52 | 74.91 | 84.40 | 80.26 |
| Discount rate 4% (Finance Ministry R-109) | 71.85 | 73.08 | 80.47 | 77.65 |
| Discount rate 10% | 75.26 | 76.80 | 88.64 | 83.03 |
| Semi-closed maintenance 5% | 73.52 | 74.91 | 88.30 | 81.64 |
| Semi-closed with 6 cages | 73.52 | 74.91 | 102.09 | 80.26 |
| Submerged extra investment 3.3 MNOK/cage | 73.52 | 77.09 | 84.40 | 80.26 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site skarvberget --cycle 4`.
