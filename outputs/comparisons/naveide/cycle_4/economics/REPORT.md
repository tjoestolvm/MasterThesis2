# Naveide, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 75 | 1,576.71 | 71.16 | 6.05 | 45.38 | 84.71 |
| submerged | harvested | 73 | 1,672.63 | 69.59 | 9.03 | 50.81 | 92.60 |
| semi_closed | harvested | 73 | 1,763.47 | 77.46 | -4.34 | 39.71 | 83.76 |
| semi_closed_to_open | harvested | 75 | 1,605.86 | 76.34 | -2.14 | 37.92 | 77.98 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 71.16 | 69.59 | 77.46 | 76.34 |
| Discount rate 4% (Finance Ministry R-109) | 69.87 | 68.33 | 74.59 | 74.34 |
| Discount rate 10% | 72.48 | 70.90 | 80.53 | 78.43 |
| Semi-closed maintenance 5% | 71.16 | 69.59 | 80.44 | 77.43 |
| Semi-closed with 6 cages | 71.16 | 69.59 | 90.91 | 76.34 |
| Submerged extra investment 3.3 MNOK/cage | 71.16 | 71.18 | 77.46 | 76.34 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 4`.
