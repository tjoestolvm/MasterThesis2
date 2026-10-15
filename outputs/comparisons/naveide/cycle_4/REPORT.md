# Naveide (locality 11611): cycle 4 biological comparison

Growth engine: **skretting_table**.

Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.

## Scenario assumptions

| Parameter | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Harvest policy | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort |
| Harvest target (kg) | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| Harvest fasting (days) | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| Site MAB (t) | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 | 3,120 |
| Initial fish | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 | 600,000 |
| Initial weight (g) | 150 | 150 | 150 | 150 | 150 | 150 | 150 | 150 | 150 | 150 | 150 |
| Cages (nursery → receiving for staged) | 6 | 6 | 3 | 1 → 6 | 1 → 6 | 1 → 6 | 1 → 6 | 1 → 6 | 1 → 6 | 1 → 6 | 1 → 6 |
| Cage volume (m³) | 60806 | 60806 | 60000 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 | 60000 → 60806 |
| Density ceiling (kg/m³) | 25 | 25 | 45 | 45 → 25 | 45 → 25 | 45 → 25 | 45 → 25 | 45 → 25 | 45 → 25 | 45 → 25 | 45 → 25 |
| Fish-count ceiling per cage | 200000 | 200000 | 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 | 600000 → 200000 |
| Temperature depth (m) | 1–15 | 15–30 | 35–35 | 35–35 → 1–15 | 35–35 → 1–15 | 35–35 → 1–15 | 35–35 → 1–15 | 35–35 → 15–30 | 35–35 → 15–30 | 35–35 → 15–30 | 35–35 → 15–30 |
| Background loss reference (78 weeks) | 10% | 10% | 2% | 2% → 10% | 2% → 10% | 2% → 10% | 2% → 10% | 2% → 10% | 2% → 10% | 2% → 10% | 2% → 10% |
| Treatment removal | None | Keeps R^0.5 of eligible lice weeks (R = lice exposure at depth) | All eligible lice weeks | All eligible lice weeks in nursery; none in open stage | All eligible lice weeks in nursery; none in open stage | All eligible lice weeks in nursery; none in open stage | All eligible lice weeks in nursery; none in open stage | All eligible lice weeks in nursery; submerged rule in grow-out | All eligible lice weeks in nursery; submerged rule in grow-out | All eligible lice weeks in nursery; submerged rule in grow-out | All eligible lice weeks in nursery; submerged rule in grow-out |
| Transfer weight (kg) | Not applicable | Not applicable | Not applicable | 1 | 0.7 | 1.5 | 2 | 1 | 0.7 | 1.5 | 2 |

Skretting 2012 table growth; clamp boundary policy. Shared FCR 1.25 is provisional; source-table FCR columns remain inactive pending verification. MAB 3,120 t. Whole-cohort harvest at the first fasting-adjusted weekly mean reaching 5 kg; 3 fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.

## Biological outcomes

| Outcome | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| policy_status | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested |
| first_harvest_date | 2021-11-29 00:00:00 | 2021-11-15 00:00:00 | 2021-11-15 00:00:00 | 2021-11-29 00:00:00 | 2021-12-06 00:00:00 | 2021-11-22 00:00:00 | 2021-11-22 00:00:00 | 2021-11-15 00:00:00 | 2021-11-22 00:00:00 | 2021-11-15 00:00:00 | 2021-11-15 00:00:00 |
| final_harvest_date | 2021-11-29 00:00:00 | 2021-11-15 00:00:00 | 2021-11-15 00:00:00 | 2021-11-29 00:00:00 | 2021-12-06 00:00:00 | 2021-11-22 00:00:00 | 2021-11-22 00:00:00 | 2021-11-15 00:00:00 | 2021-11-22 00:00:00 | 2021-11-15 00:00:00 | 2021-11-15 00:00:00 |
| days_to_first_harvest | 455 | 441 | 441 | 455 | 462 | 448 | 448 | 441 | 448 | 441 | 441 |
| days_to_final_harvest | 455 | 441 | 441 | 455 | 462 | 448 | 448 | 441 | 448 | 441 | 441 |
| harvested_fish | 542,547.15 | 553,059.14 | 591,211.68 | 555,041.09 | 551,800.21 | 560,750.75 | 564,251.95 | 565,795.14 | 562,536.63 | 570,638.31 | 574,201.24 |
| harvested_live_biomass_t | 2,730.01 | 2,818.87 | 2,971.95 | 2,780.49 | 2,819.31 | 2,856.12 | 2,880.86 | 2,828.98 | 2,895.76 | 2,907.97 | 2,926.94 |
| mean_harvest_weight_kg | 5.03 | 5.10 | 5.03 | 5.01 | 5.11 | 5.09 | 5.11 | 5.00 | 5.15 | 5.10 | 5.10 |
| background_deaths_percent | 7.68 | 7.40 | 1.46 | 5.56 | 6.10 | 4.59 | 3.99 | 5.27 | 5.81 | 4.46 | 3.86 |
| treatment_deaths_percent | 1.89 | 0.42 | 0.00 | 1.94 | 1.93 | 1.95 | 1.97 | 0.43 | 0.43 | 0.44 | 0.44 |
| harvested_percent | 90.42 | 92.18 | 98.54 | 92.51 | 91.97 | 93.46 | 94.04 | 94.30 | 93.76 | 95.11 | 95.70 |
| remaining_percent | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| weeks_after_observed_fallowing | 1 | 0 | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| remaining_fish | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| remaining_biomass_t | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| cumulative_feed_t | 3,460.19 | 3,531.55 | 3,623.91 | 3,517.99 | 3,572.79 | 3,608.59 | 3,632.60 | 3,536.02 | 3,627.46 | 3,630.17 | 3,646.26 |
| retained_treatment_weeks | 9 | 2 | 0 | 9 | 9 | 9 | 9 | 2 | 2 | 2 | 2 |
| eligible_lice_weeks | 0 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 |
| lice_exposure_ratio | — | 0.03 | — | — | — | — | — | 0.03 | 0.03 | 0.03 | 0.03 |
| retained_lice_share | — | 0.17 | — | — | — | — | — | 0.17 | 0.17 | 0.17 | 0.17 |
| treatment_weighted_exposure | 4.50 | 1.00 | 0.00 | 4.50 | 4.50 | 4.50 | 4.50 | 1.00 | 1.00 | 1.00 | 1.00 |
| peak_standing_biomass_t | 2,734.69 | 2,823.46 | 2,972.88 | 2,785.25 | 2,824.25 | 2,860.90 | 2,885.67 | 2,833.59 | 2,900.60 | 2,912.71 | 2,931.70 |
| capacity_status | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass |
| harvest_window_status | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable | not_applicable |
| temperature_boundary_weeks | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| weight_boundary_weeks | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Days are elapsed from assumed stocking. Death percentages use initial fish. Weighted exposure sums weekly retained treatment-coverage fractions, not independent whole-site treatments. Treatment counts cover simulated production only, including the final harvest week. Peak biomass uses the pre-mortality capacity proxy; the curve shows closing live biomass. Pass means no recorded breach in simulated weeks, not guaranteed future feasibility. Incomplete scenarios retain fish and have no final-harvest date. Production may continue up to the configured extension beyond observed fallowing so that every strategy can reach harvest; extension weeks use environmental data only, with no intervention records (weeks_after_observed_fallowing).

![Growth and temperature](growth_and_temperature.png)

Top: mean weight; filled circle = whole-cohort harvest (including weekly overshoot above the target), open circle = not harvested by the end of input, diamond = transfer, cross = policy failure. Second: weight difference from conventional. Third: weekly exposure temperature. Bottom: weeks with retained treatments. The staged strategy is dashed because it coincides with semi-closed before transfer and with conventional afterwards.

![Biomass and harvest](biomass_and_harvest.png)

Standing biomass and surviving fish before collection; the final point is the harvested (filled) or remaining (open) stock.

![Fish lost by cause](cohort_outcomes.png)

Losses as a percentage of stocked fish; the axis labels state the harvested or remaining share.
Survival differences partly reflect assumed background mortality and treatment removal. Semi-closed 2% over 78 weeks is an extrapolated reference, not a measured full-cycle result. Equal fish numbers do not imply equal investment or utilisation.

## Reproduce

Run `python run_harvest_comparison.py --site      locality_id locality_name  ... temperature_observed  is_fallow_clean
0          11611       Naveide  ...                 True            False
1          11611       Naveide  ...                 True            False
2          11611       Naveide  ...                 True            False
3          11611       Naveide  ...                 True            False
4          11611       Naveide  ...                 True            False
..           ...           ...  ...                  ...              ...
590        11611       Naveide  ...                 True             None
591        11611       Naveide  ...                 True             None
592        11611       Naveide  ...                 True             None
593        11611       Naveide  ...                 True             None
594        11611       Naveide  ...                 True             None

[595 rows x 43 columns] --cycle 4` to overwrite these files. Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. Use results only when `run_manifest.json` says `complete`. `details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.

## Growth source

Skretting (2012), publicly reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Bilinear interpolation; seven daily percentage updates per weekly temperature. The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; audit counts include within-week potential growth. TGC is retained only as a reference for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.
