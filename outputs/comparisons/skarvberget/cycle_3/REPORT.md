# Skarvberget (locality 11357): cycle 3 biological comparison

Growth engine: **skretting_table**.

Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.

## Scenario assumptions

| Parameter | Conventional | Submerged | Semi-closed | Semi-closed to open |
| --- | --- | --- | --- | --- |
| Harvest policy | whole_cohort | whole_cohort | whole_cohort | whole_cohort |
| Harvest target (kg) | 5 | 5 | 5 | 5 |
| Harvest fasting (days) | 3 | 3 | 3 | 3 |
| Site MAB (t) | 4,500 | 4,500 | 4,500 | 4,500 |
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

Skretting 2012 table growth; clamp boundary policy. Shared FCR 1.25 is provisional; source-table FCR columns remain inactive pending verification. MAB 4,500 t. Whole-cohort harvest at the first fasting-adjusted weekly mean reaching 5 kg; 3 fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.

## Biological outcomes

| Outcome | Conventional | Submerged | Semi-closed | Semi-closed to open |
| --- | --- | --- | --- | --- |
| policy_status | harvested | harvested | harvested | harvested |
| first_harvest_date | 2021-11-01 00:00:00 | 2021-11-08 00:00:00 | 2021-11-15 00:00:00 | 2021-11-22 00:00:00 |
| final_harvest_date | 2021-11-01 00:00:00 | 2021-11-08 00:00:00 | 2021-11-15 00:00:00 | 2021-11-22 00:00:00 |
| days_to_first_harvest | 532 | 539 | 546 | 553 |
| days_to_final_harvest | 532 | 539 | 546 | 553 |
| harvested_fish | 551,880.23 | 552,733.76 | 588,000.00 | 560,483.56 |
| harvested_live_biomass_t | 2,797.34 | 2,765.04 | 2,945.39 | 2,838.09 |
| mean_harvest_weight_kg | 5.07 | 5.00 | 5.01 | 5.06 |
| background_deaths_percent | 7.52 | 7.63 | 2.00 | 6.08 |
| treatment_deaths_percent | 0.50 | 0.25 | 0.00 | 0.51 |
| harvested_percent | 91.98 | 92.12 | 98.00 | 93.41 |
| remaining_percent | 0.00 | 0.00 | 0.00 | 0.00 |
| weeks_after_observed_fallowing | 0 | 0 | 0 | 0 |
| remaining_fish | 0.00 | 0.00 | 0.00 | 0.00 |
| remaining_biomass_t | 0.00 | 0.00 | 0.00 | 0.00 |
| cumulative_feed_t | 3,500.81 | 3,457.26 | 3,598.62 | 3,546.64 |
| retained_treatment_weeks | 4 | 2 | 1 | 4 |
| eligible_lice_weeks | 0 | 3 | 3 | 3 |
| lice_exposure_ratio | — | 0.03 | — | — |
| retained_lice_share | — | 0.18 | — | — |
| treatment_weighted_exposure | 2.50 | 1.50 | 1.00 | 2.50 |
| peak_standing_biomass_t | 2,800.23 | 2,767.90 | 2,946.15 | 2,841.68 |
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

Run `python run_harvest_comparison.py --site      locality_id locality_name  ... temperature_observed  is_fallow_clean
0          11357   Skarvberget  ...                 True            False
1          11357   Skarvberget  ...                 True            False
2          11357   Skarvberget  ...                 True            False
3          11357   Skarvberget  ...                 True            False
4          11357   Skarvberget  ...                 True            False
..           ...           ...  ...                  ...              ...
597        11357   Skarvberget  ...                 True             None
598        11357   Skarvberget  ...                 True             None
599        11357   Skarvberget  ...                 True             None
600        11357   Skarvberget  ...                 True             None
601        11357   Skarvberget  ...                 True             None

[602 rows x 43 columns] --cycle 3` to overwrite these files. Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. Use results only when `run_manifest.json` says `complete`. `details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.

## Growth source

Skretting (2012), publicly reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Bilinear interpolation; seven daily percentage updates per weekly temperature. The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; audit counts include within-week potential growth. TGC is retained only as a reference for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.
