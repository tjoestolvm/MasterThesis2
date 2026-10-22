# Naveide, cycle 5: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 80 | 1,444.06 | 1.71 | 0.00 | False | 87.81 | -18.40 | 17.51 | 53.41 |
| submerged | harvested | 73 | 1,669.24 | 2.10 | 0.00 | False | 80.81 | -9.69 | 32.00 | 73.70 |
| semi_closed | harvested | 71 | 1,812.89 | 2.28 | 212.87 | True | 85.05 | -18.22 | 27.12 | 72.46 |
| semi_closed_to_open | harvested | 59 | 1,984.63 | 1.72 | 65.27 | False | 88.67 | -26.66 | 22.08 | 70.83 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 87.81 | 80.81 | 85.05 | 88.67 |
| Discount rate 4% (Finance Ministry R-109) | 80.68 | 74.97 | 78.78 | 81.60 |
| Discount rate 10% | 94.96 | 86.66 | 91.47 | 95.79 |
| Semi-closed maintenance 5% | 87.81 | 80.81 | 87.94 | 89.14 |
| Semi-closed with 6 cages | 87.81 | 80.81 | 98.11 | 88.67 |
| Submerged extra investment 3.3 MNOK/cage | 87.81 | 82.40 | 85.05 | 88.67 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, treatment_cost_nok_per_cage_treatment, site_fte, electricity_price_nok_per_kwh, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.cage.investment_nok, semi_closed.maintenance_share_of_investment_per_year, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 5`.
