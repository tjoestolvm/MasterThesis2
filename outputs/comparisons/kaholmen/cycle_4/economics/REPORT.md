# Kåholmen, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 94 | 1,262.13 | 73.30 | 2.16 | 33.82 | 65.48 |
| submerged | harvested | 93 | 1,284.98 | 73.44 | 2.01 | 34.27 | 66.53 |
| semi_closed | harvested | 93 | 1,391.85 | 82.96 | -11.13 | 23.82 | 58.76 |
| semi_closed_to_open | harvested | 94 | 1,303.69 | 79.35 | -5.69 | 27.01 | 59.72 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 73.30 | 73.44 | 82.96 | 79.35 |
| Discount rate 4% (Finance Ministry R-109) | 71.85 | 71.95 | 79.50 | 77.06 |
| Discount rate 10% | 74.78 | 74.98 | 86.67 | 81.76 |
| Fallow 9 weeks (legal minimum) | 71.19 | 71.21 | 79.10 | 76.31 |
| Semi-closed maintenance 5% | 73.30 | 73.44 | 86.71 | 80.69 |
| Semi-closed with 6 cages | 73.30 | 73.44 | 99.95 | 79.35 |
| Submerged extra investment 3.3 MNOK/cage | 73.30 | 75.49 | 82.96 | 79.35 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 4`.
