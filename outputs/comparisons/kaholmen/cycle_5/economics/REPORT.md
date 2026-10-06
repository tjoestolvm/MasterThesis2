# Kåholmen, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 91 | 1,305.86 | 72.90 | 2.75 | 35.58 | 68.40 |
| submerged | harvested | 90 | 1,330.92 | 72.84 | 2.90 | 36.37 | 69.85 |
| semi_closed | harvested | 89 | 1,444.99 | 81.73 | -9.80 | 26.57 | 62.94 |
| semi_closed_to_open | harvested | 92 | 1,334.50 | 79.01 | -5.38 | 28.14 | 61.66 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 72.90 | 72.84 | 81.73 | 79.01 |
| Discount rate 4% (Finance Ministry R-109) | 71.52 | 71.41 | 78.45 | 76.79 |
| Discount rate 10% | 74.33 | 74.31 | 85.25 | 81.36 |
| Fallow 9 weeks (legal minimum) | 70.80 | 70.62 | 77.85 | 75.98 |
| Semi-closed maintenance 5% | 72.90 | 72.84 | 85.34 | 80.32 |
| Semi-closed with 6 cages | 72.90 | 72.84 | 97.93 | 79.01 |
| Submerged extra investment 3.3 MNOK/cage | 72.90 | 74.82 | 81.73 | 79.01 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 5`.
