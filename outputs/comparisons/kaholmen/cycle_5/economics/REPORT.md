# Kåholmen, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 77 | 1,543.29 | 70.95 | 6.24 | 44.68 | 83.13 |
| submerged | harvested | 75 | 1,602.80 | 70.09 | 7.85 | 47.83 | 87.82 |
| semi_closed | harvested | 75 | 1,714.72 | 78.11 | -5.33 | 37.45 | 80.22 |
| semi_closed_to_open | harvested | 78 | 1,574.03 | 76.19 | -1.86 | 37.33 | 76.52 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 70.95 | 70.09 | 78.11 | 76.19 |
| Discount rate 4% (Finance Ministry R-109) | 69.62 | 68.77 | 75.16 | 74.12 |
| Discount rate 10% | 72.31 | 71.45 | 81.28 | 78.36 |
| Semi-closed maintenance 5% | 70.95 | 70.09 | 81.18 | 77.30 |
| Semi-closed with 6 cages | 70.95 | 70.09 | 91.97 | 76.19 |
| Submerged extra investment 3.3 MNOK/cage | 70.95 | 71.75 | 78.11 | 76.19 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 5`.
