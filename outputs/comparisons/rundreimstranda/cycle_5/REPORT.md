# Rundreimstranda (locality 13612): cycle 5 biological comparison

Growth engine: **skretting_table**.

Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.

## Scenario assumptions

| Parameter | Conventional | Submerged | Semi-closed | Semi-closed to open |
| --- | --- | --- | --- | --- |
| Harvest policy | whole_cohort | whole_cohort | whole_cohort | whole_cohort |
| Harvest target (kg) | 5 | 5 | 5 | 5 |
| Harvest fasting (days) | 3 | 3 | 3 | 3 |
| Site MAB (t) | 4,680 | 4,680 | 4,680 | 4,680 |
| Initial fish | 600,000 | 600,000 | 600,000 | 600,000 |
| Initial weight (g) | 150 | 150 | 150 | 150 |
| Cages (nursery → receiving for staged) | 6 | 6 | 3 | 1 → 6 |
| Cage volume (m³) | 60806 | 60806 | 60000 | 60000 → 60806 |
| Density ceiling (kg/m³) | 25 | 25 | 45 | 45 → 25 |
| Fish-count ceiling per cage | 200000 | 200000 | 200000 | 600000 → 200000 |
| Temperature depth (m) | 1–15 | 15–30 | 35–35 | 35–35 → 1–15 |
| Background loss reference (78 weeks) | 7.73862% | 7.73862% | 2% | 2% → 7.73862% |
| Treatment removal | None | Keeps R^0.5 of eligible lice weeks (R = lice exposure at depth) | All eligible lice weeks | All eligible lice weeks in nursery; none in open stage |
| Transfer weight (kg) | Not applicable | Not applicable | Not applicable | 1 |

Skretting 2012 table growth; clamp boundary policy. Shared FCR 1.25 is provisional; source-table FCR columns remain inactive pending verification. MAB 4,680 t. Whole-cohort harvest at the first fasting-adjusted weekly mean reaching 5 kg; 3 fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.

## Biological outcomes

| Outcome | Conventional | Submerged | Semi-closed | Semi-closed to open |
| --- | --- | --- | --- | --- |
| policy_status | harvested | harvested | harvested | harvested |
| first_harvest_date | 2023-02-06 00:00:00 | 2022-12-12 00:00:00 | 2022-12-05 00:00:00 | 2023-01-30 00:00:00 |
| final_harvest_date | 2023-02-06 00:00:00 | 2022-12-12 00:00:00 | 2022-12-05 00:00:00 | 2023-01-30 00:00:00 |
| days_to_first_harvest | 532 | 476 | 469 | 525 |
| days_to_final_harvest | 532 | 476 | 469 | 525 |
| harvested_fish | 533,788.44 | 546,812.75 | 579,107.46 | 543,091.65 |
| harvested_live_biomass_t | 2,686.51 | 2,807.07 | 2,955.16 | 2,760.93 |
| mean_harvest_weight_kg | 5.03 | 5.13 | 5.10 | 5.08 |
| background_deaths_percent | 7.47 | 6.75 | 1.71 | 5.86 |
| treatment_deaths_percent | 3.57 | 2.11 | 1.77 | 3.63 |
| harvested_percent | 88.96 | 91.14 | 96.52 | 90.52 |
| remaining_percent | 0.00 | 0.00 | 0.00 | 0.00 |
| weeks_after_observed_fallowing | 2 | 0 | 0 | 1 |
| remaining_fish | 0.00 | 0.00 | 0.00 | 0.00 |
| remaining_biomass_t | 0.00 | 0.00 | 0.00 | 0.00 |
| cumulative_feed_t | 3,448.29 | 3,558.31 | 3,656.11 | 3,541.90 |
| retained_treatment_weeks | 19 | 11 | 9 | 19 |
| eligible_lice_weeks | 0 | 10 | 10 | 10 |
| lice_exposure_ratio | — | 0.04 | — | — |
| retained_lice_share | — | 0.19 | — | — |
| treatment_weighted_exposure | 11.50 | 7.50 | 6.50 | 11.50 |
| peak_standing_biomass_t | 2,692.07 | 2,809.97 | 2,955.92 | 2,766.64 |
| capacity_status | pass | pass | pass | pass |
| harvest_window_status | not_applicable | not_applicable | not_applicable | not_applicable |
| temperature_boundary_weeks | 0 | 0 | 0 | 0 |
| weight_boundary_weeks | 0 | 0 | 0 | 0 |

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

[612 rows x 43 columns] --cycle 5` to overwrite these files. Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. Use results only when `run_manifest.json` says `complete`. `details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.

## Growth source

Skretting (2012), publicly reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Bilinear interpolation; seven daily percentage updates per weekly temperature. The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; audit counts include within-week potential growth. TGC is retained only as a reference for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.
