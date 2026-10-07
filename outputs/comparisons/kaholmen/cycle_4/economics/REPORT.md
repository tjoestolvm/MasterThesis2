# Kåholmen, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 80 | 1,483.00 | 71.33 | 5.41 | 42.28 | 79.15 |
| submerged | harvested | 79 | 1,512.63 | 71.37 | 5.47 | 43.10 | 80.74 |
| semi_closed | harvested | 79 | 1,638.51 | 79.36 | -7.12 | 33.65 | 74.42 |
| semi_closed_to_open | harvested | 80 | 1,531.84 | 76.52 | -2.31 | 35.77 | 73.86 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 71.33 | 71.37 | 79.36 | 76.52 |
| Discount rate 4% (Finance Ministry R-109) | 69.95 | 69.94 | 76.23 | 74.39 |
| Discount rate 10% | 72.76 | 72.83 | 82.72 | 78.76 |
| Semi-closed maintenance 5% | 71.33 | 71.37 | 82.58 | 77.67 |
| Semi-closed with 6 cages | 71.33 | 71.37 | 94.03 | 76.52 |
| Submerged extra investment 3.3 MNOK/cage | 71.33 | 73.13 | 79.36 | 76.52 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, sites.naveide.fallow_weeks, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site kaholmen --cycle 4`.
