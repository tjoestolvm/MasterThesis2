# Naveide, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 99 | 1,181.37 | 76.20 | -1.43 | 28.45 | 58.34 |
| submerged | harvested | 96 | 1,253.38 | 74.14 | 1.09 | 32.86 | 64.64 |
| semi_closed | harvested | 94 | 1,371.59 | 82.64 | -10.64 | 24.17 | 58.98 |
| semi_closed_to_open | harvested | 99 | 1,218.05 | 82.50 | -9.24 | 21.57 | 52.39 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 76.20 | 74.14 | 82.64 | 82.50 |
| Discount rate 4% (Finance Ministry R-109) | 74.75 | 72.74 | 79.36 | 80.18 |
| Discount rate 10% | 77.68 | 75.58 | 86.15 | 84.93 |
| Fallow 9 weeks (legal minimum) | 72.80 | 70.62 | 76.49 | 77.59 |
| Semi-closed maintenance 5% | 76.20 | 74.14 | 86.41 | 83.91 |
| Semi-closed with 6 cages | 76.20 | 74.14 | 99.49 | 82.50 |
| Submerged extra investment 3.3 MNOK/cage | 76.20 | 76.23 | 82.64 | 82.50 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 5`.
