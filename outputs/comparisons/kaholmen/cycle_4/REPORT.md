# Kåholmen (locality 12348): cycle 4 biological comparison

Growth engine: **skretting_table**.

Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.

## Scenario assumptions

| Parameter | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Harvest policy | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort | whole_cohort |
| Harvest target (kg) | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| Harvest fasting (days) | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| Site MAB (t) | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 | 3,900 |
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

Skretting 2012 table growth; clamp boundary policy. Shared FCR 1.25 is provisional; source-table FCR columns remain inactive pending verification. MAB 3,900 t. Whole-cohort harvest at the first fasting-adjusted weekly mean reaching 5 kg; 3 fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.

## Biological outcomes

| Outcome | Conventional | Submerged | Semi-closed | Semi-closed to open | Semi-closed → open (700 g) | Semi-closed → open (1,500 g) | Semi-closed → open (2,000 g) | Semi-closed → submerged | Semi-closed → submerged (700 g) | Semi-closed → submerged (1,500 g) | Semi-closed → submerged (2,000 g) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| policy_status | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested | harvested |
| first_harvest_date | 2022-01-31 00:00:00 | 2022-01-24 00:00:00 | 2022-01-24 00:00:00 | 2022-01-31 00:00:00 | 2022-02-07 00:00:00 | 2022-02-07 00:00:00 | 2022-02-07 00:00:00 | 2022-01-24 00:00:00 | 2022-01-31 00:00:00 | 2022-01-31 00:00:00 | 2022-01-31 00:00:00 |
| final_harvest_date | 2022-01-31 00:00:00 | 2022-01-24 00:00:00 | 2022-01-24 00:00:00 | 2022-01-31 00:00:00 | 2022-02-07 00:00:00 | 2022-02-07 00:00:00 | 2022-02-07 00:00:00 | 2022-01-24 00:00:00 | 2022-01-31 00:00:00 | 2022-01-31 00:00:00 | 2022-01-31 00:00:00 |
| days_to_first_harvest | 490 | 483 | 483 | 490 | 497 | 497 | 497 | 483 | 490 | 490 | 490 |
| days_to_final_harvest | 490 | 483 | 483 | 490 | 497 | 497 | 497 | 483 | 490 | 490 | 490 |
| harvested_fish | 544,965.00 | 548,466.06 | 590,011.61 | 561,422.70 | 556,003.88 | 564,269.41 | 567,000.88 | 565,029.49 | 559,591.73 | 567,910.60 | 570,659.70 |
| harvested_live_biomass_t | 2,738.94 | 2,758.87 | 2,988.32 | 2,829.14 | 2,832.29 | 2,870.27 | 2,858.24 | 2,830.91 | 2,848.68 | 2,886.04 | 2,884.38 |
| mean_harvest_weight_kg | 5.03 | 5.03 | 5.06 | 5.04 | 5.09 | 5.09 | 5.04 | 5.01 | 5.09 | 5.08 | 5.05 |
| background_deaths_percent | 8.54 | 8.38 | 1.66 | 5.78 | 6.68 | 5.30 | 4.84 | 5.61 | 6.52 | 5.13 | 4.67 |
| treatment_deaths_percent | 0.63 | 0.21 | 0.00 | 0.65 | 0.65 | 0.66 | 0.66 | 0.22 | 0.22 | 0.22 | 0.22 |
| harvested_percent | 90.83 | 91.41 | 98.34 | 93.57 | 92.67 | 94.04 | 94.50 | 94.17 | 93.27 | 94.65 | 95.11 |
| remaining_percent | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| weeks_after_observed_fallowing | 6 | 5 | 5 | 6 | 7 | 7 | 7 | 5 | 6 | 6 | 6 |
| remaining_fish | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| remaining_biomass_t | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| cumulative_feed_t | 3,457.26 | 3,467.90 | 3,648.54 | 3,563.61 | 3,576.90 | 3,614.73 | 3,592.41 | 3,550.02 | 3,582.44 | 3,619.17 | 3,610.39 |
| retained_treatment_weeks | 4 | 1 | 0 | 4 | 4 | 4 | 3 | 1 | 1 | 1 | 1 |
| eligible_lice_weeks | 0 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| lice_exposure_ratio | — | 0.03 | — | — | — | — | — | 0.03 | 0.03 | 0.03 | 0.03 |
| retained_lice_share | — | 0.18 | — | — | — | — | — | 0.18 | 0.18 | 0.18 | 0.18 |
| treatment_weighted_exposure | 2.50 | 0.50 | 0.00 | 2.50 | 2.50 | 2.50 | 1.50 | 0.50 | 0.50 | 0.50 | 0.50 |
| peak_standing_biomass_t | 2,744.11 | 2,764.00 | 2,989.38 | 2,834.48 | 2,837.72 | 2,875.77 | 2,863.72 | 2,836.17 | 2,854.06 | 2,891.49 | 2,889.83 |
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
0          12348      Kåholmen  ...                 True            False
1          12348      Kåholmen  ...                 True            False
2          12348      Kåholmen  ...                 True            False
3          12348      Kåholmen  ...                 True            False
4          12348      Kåholmen  ...                 True            False
..           ...           ...  ...                  ...              ...
606        12348      Kåholmen  ...                False             None
607        12348      Kåholmen  ...                 True             None
608        12348      Kåholmen  ...                 True             None
609        12348      Kåholmen  ...                 True             None
610        12348      Kåholmen  ...                 True             None

[611 rows x 43 columns] --cycle 4` to overwrite these files. Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. Use results only when `run_manifest.json` says `complete`. `details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.

## Growth source

Skretting (2012), publicly reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Bilinear interpolation; seven daily percentage updates per weekly temperature. The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; audit counts include within-week potential growth. TGC is retained only as a reference for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.
