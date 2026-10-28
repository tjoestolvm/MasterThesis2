# Naveide, cycle 4: economic comparison

Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. cycle_weeks = weeks the (grow-out) site is occupied per cohort; output and EAV are per site-year. protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). Prices are scenarios, not forecasts.

| scenario_id | status | cycle_weeks | gutted_t_per_year | live_t_per_mtb_tonne_year | protected_mtb_tonne_years | unntak_eligible | lcop_nok_per_kg_gutted | eav_mnok_per_year_at_75 | eav_mnok_per_year_at_100 | eav_mnok_per_year_at_125 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| conventional_matched | harvested | 77 | 519.39 | 1.92 | 0.00 | False | 75.71 | -0.37 | 12.57 | 25.50 |
| submerged | harvested | 73 | 555.41 | 2.09 | 0.00 | False | 73.35 | 0.91 | 14.79 | 28.66 |
| semi_closed | harvested | 74 | 593.57 | 2.12 | 30.59 | True | 87.40 | -7.35 | 7.47 | 22.28 |
| semi_closed_to_open | harvested | 58 | 696.60 | 1.93 | 2.33 | False | 81.30 | -4.31 | 12.80 | 29.92 |

![Cost breakdown](cost_breakdown.png)

## Sensitivity (one parameter at a time)

| LCOP, NOK/kg gutted | conventional_matched | submerged | semi_closed | semi_closed_to_open |
| --- | --- | --- | --- | --- |
| Base case | 75.71 | 73.35 | 87.40 | 81.30 |
| Discount rate 4% (Finance Ministry R-109) | 68.25 | 66.48 | 78.65 | 73.04 |
| Discount rate 10% | 80.35 | 77.62 | 92.98 | 86.50 |
| Submerged extra investment 3.3 MNOK/cage | 75.71 | 74.07 | 87.40 | 81.30 |
| Semi-closed unit 52 MNOK (manufacturer budget about 1,000 NOK/m3, Seafarming Systems Aquatraz C2) | 75.71 | 73.35 | 85.86 | 80.80 |
| Semi-closed unit 66.7 MNOK (Akvafuture final report 2020, Table 5-1: 6.38 MNOK per 6,000 m3, 2019 NOK x 133.6/110.8) | 75.71 | 73.35 | 89.95 | 82.12 |
| Red-area cut usable in closed units 16.94% in PO3 and PO4 (accumulated cuts; 2026 draft regulation, utilisation 83.06%) | 75.71 | 73.35 | 85.81 | 81.16 |

![Sensitivity](sensitivity.png)

Cases are defined in `config/economics/sensitivity.json`; full results including EAV in `sensitivity.csv`.

Parameters labelled assumption or scenario: discount_rate_real_annual, price_scenarios_nok_per_kg_gutted, smolt_price_nok_per_fish, site_cost_share_per_unit, conventional.per_cage.ring_and_mooring.investment_nok, conventional.per_cage.net.investment_nok, conventional.per_cage.equipment.investment_nok, conventional.energy_kwh_per_cage_year, conventional.extra_fte_per_site, submerged.per_cage.submergence_extra.investment_nok, submerged.per_cage.submergence_extra.economic_life_years, submerged.energy_kwh_per_cage_year, submerged.extra_fte_per_site, semi_closed.per_cage.mooring.investment_nok, semi_closed.per_cage.net.investment_nok, semi_closed.energy_kwh_per_cage_year, semi_closed.meets_closed_unit_conditions, sites.naveide.fallow_weeks, sites.naveide.red_area_capacity_cut_share, sites.kaholmen.fallow_weeks, sites.rundreimstranda.fallow_weeks, sites.hestholmen.fallow_weeks, sites.grasholman.fallow_weeks, sites.skarvberget.fallow_weeks.
Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.

Reproduce: `python run_economic_comparison.py --site naveide --cycle 4`.
