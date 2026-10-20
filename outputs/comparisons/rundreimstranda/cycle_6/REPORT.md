# Rundreimstranda (locality 13612): cycle 6 biological comparison

Growth engine: **skretting_table**.

Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.

## Scenario assumptions

| Parameter | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Harvest policy | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort |
| Harvest target (kg) | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| Harvest fasting (days) | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| Site MAB (t) | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 | 4,680 |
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

Skretting 2012 table growth; clamp boundary policy. Shared FCR 1.25 is provisional; source-table FCR columns remain inactive pending verification. MAB 4,680 t. Whole-cohort harvest at the first fasting-adjusted weekly mean reaching 5 kg; 3 fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.

## Biological outcomes

| Outcome | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| policy_status | target_not_reached_within_input | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested |
| first_harvest_date | — | 2025-12-15 00:00:00 | 2025-12-15 00:00:00 | 2025-12-22 00:00:00 | 2025-12-29 00:00:00 | 2025-12-15 00:00:00 | 2025-12-15 00:00:00 | 2025-12-08 00:00:00 | 2025-12-15 00:00:00 | 2025-12-08 00:00:00 | 2025-12-15 00:00:00 |
| final_harvest_date | — | 2025-12-15 00:00:00 | 2025-12-15 00:00:00 | 2025-12-22 00:00:00 | 2025-12-29 00:00:00 | 2025-12-15 00:00:00 | 2025-12-15 00:00:00 | 2025-12-08 00:00:00 | 2025-12-15 00:00:00 | 2025-12-08 00:00:00 | 2025-12-15 00:00:00 |
| days_to_first_harvest | — | 434.00 | 434.00 | 441.00 | 448.00 | 434.00 | 434.00 | 427.00 | 434.00 | 427.00 | 434.00 |
| days_to_final_harvest | — | 434.00 | 434.00 | 441.00 | 448.00 | 434.00 | 434.00 | 427.00 | 434.00 | 427.00 | 434.00 |
| harvested_fish | 0.00 | 553,492.16 | 591,396.23 | 560,592.60 | 553,580.03 | 568,452.19 | 574,596.80 | 571,974.06 | 564,867.26 | 575,953.34 | 578,199.56 |
| harvested_live_biomass_t | 0.00 | 2,788.13 | 2,996.21 | 2,852.87 | 2,779.36 | 2,853.93 | 2,881.26 | 2,861.00 | 2,845.41 | 2,882.93 | 2,949.96 |
| mean_harvest_weight_kg | — | 5.04 | 5.07 | 5.09 | 5.02 | 5.02 | 5.01 | 5.00 | 5.04 | 5.01 | 5.10 |
| background_deaths_percent | 7.45 | 7.23 | 1.43 | 4.93 | 5.59 | 4.13 | 3.62 | 4.67 | 5.33 | 4.01 | 3.63 |
| treatment_deaths_percent | 2.71 | 0.52 | 0.00 | 1.64 | 2.15 | 1.13 | 0.61 | 0.00 | 0.53 | 0.00 | 0.00 |
| harvested_percent | 0.00 | 92.25 | 98.57 | 93.43 | 92.26 | 94.74 | 95.77 | 95.33 | 94.14 | 95.99 | 96.37 |
| remaining_percent | 89.84 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| weeks_after_observed_fallowing | 16 | 14 | 14 | 15 | 16 | 14 | 14 | 13 | 14 | 13 | 14 |
| remaining_fish | 539,052.34 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| remaining_biomass_t | 2,584.99 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| cumulative_feed_t | 3,239.97 | 3,474.99 | 3,652.98 | 3,575.74 | 3,489.33 | 3,561.64 | 3,581.05 | 3,552.95 | 3,543.04 | 3,574.40 | 3,656.26 |
| retained_treatment_weeks | 10 | 1 | 0 | 5 | 6 | 4 | 2 | 0 | 1 | 0 | 0 |
| eligible_lice_weeks | 0 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| lice_exposure_ratio | — | 0.01 | — | — | — | — | — | 0.01 | 0.01 | 0.01 | 0.01 |
| retained_lice_share | — | 0.11 | — | — | — | — | — | 0.11 | 0.11 | 0.11 | 0.11 |
| treatment_weighted_exposure | 7.50 | 1.00 | 0.00 | 3.33 | 4.33 | 2.33 | 1.17 | 0.00 | 1.00 | 0.00 | 0.00 |
| peak_standing_biomass_t | 2,589.31 | 2,792.55 | 2,997.12 | 2,857.51 | 2,784.01 | 2,858.45 | 2,885.83 | 2,865.41 | 2,849.92 | 2,887.37 | 2,954.64 |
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

Run `python run_harvest_comparison.py --site      locality_id    locality_name  ... temperature_observed  is_fallow_clean
0          13612  Rundreimstranda  ...                 True            False
1          13612  Rundreimstranda  ...                 True            False
2          13612  Rundreimstranda  ...                 True            False
3          13612  Rundreimstranda  ...                 True            False
4          13612  Rundreimstranda  ...                 True            False
..           ...              ...  ...                  ...              ...
607        13612  Rundreimstranda  ...                 True             None
608        13612  Rundreimstranda  ...                 True             None
609        13612  Rundreimstranda  ...                 True             None
610        13612  Rundreimstranda  ...                 True             None
611        13612  Rundreimstranda  ...                 True             None

[612 rows x 43 columns] --cycle 6` to overwrite these files. Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. Use results only when `run_manifest.json` says `complete`. `details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.

## Growth source

Skretting (2012), publicly reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Bilinear interpolation; seven daily percentage updates per weekly temperature. The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; audit counts include within-week potential growth. TGC is retained only as a reference for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.
