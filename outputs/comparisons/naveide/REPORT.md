# Shared cage harvest policy (increment 3)

1 cage(s) per week; 3 fasting days for the selected cage; planned mean-weight window 4.5-5.5 kg.
Fasting duration is a provisional assumption, not a universal recommendation. Transport capacity is unverified unless harvest_max_batch_biomass_kg is configured; cage operations do not represent verified boatloads.
The scheduler tests delaying collection by one week, then emptying eligible cages in weekly slots. It begins clearance when delay would violate capacity or the upper weight limit. Once started, it collects eligible cages each week. Start-week mean weight must meet the minimum. The horizon is at most ceil(occupied cages / weekly slots)+1 weeks, using only available replay inputs.
This is a deterministic perfect-information heuristic, not an optimal harvest plan or an operational forecast. A flagged failure does not prove no other schedule exists. No temperatures or treatments are extrapolated beyond observed active periods.
Each cage retains its own state. Only selected cages receive harvest fasting. On the treatment-covered fraction, fasting periods are assumed maximally overlapping because treatment dates are unknown. Original treatment coverage fractions are applied uniformly to occupied cages; actual cage identities are unknown.
All fish grow, receive feed on feeding days, and experience baseline then treatment mortality before end-week collection. Pre-mortality capacity checks precede collection. Empty cages provide no density dilution for occupied cages. Fasting models lost growth and feed, without adding shrinkage or transport mortality.
Depth, oxygen, air access and the unverified 60 m installation requirement remain unchanged. Operational clearance does not establish submerged-site feasibility.

Semi-closed is full-cycle: 35 m intake, 45 kg/m3 ceiling, 6 assumed 60,000 m3 units, zero eligible lice episodes. Shared stocking of 600,000 fish, MAB and harvest policy; background mortality assumed 2% over 78 weeks for semi-closed versus 10% for the others. No transfer or verified site approval is implied.
Staged scenarios: one nursery unit transfers to six grow-out cages at its configured target weight (700 g, 1,000 g, 1,500 g or 2,000 g for both open and submerged scenarios), with 3 transfer-fasting days and zero additional transfer deaths. Grow-out may be conventional or submerged, with temperature exposure and treatment schedules from its configured strategy. Fish, age and cumulative accounts continue; the nursery 600,000-fish capacity is an unverified scenario assumption. See details/transfer_events.csv.
| Cycle | Scenario | Status | First harvest | End date | Cages harvested | Harvested biomass (t) | Mean harvest weight (kg) | Fish remaining |
|---|---|---|---|---|---:|---:|---:|---:|
| 4 | conventional_matched | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 543,476 |
| 4 | submerged | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 549,648 |
| 4 | semi_closed | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 591,022 |
| 4 | semi_closed_to_open | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 559,889 |
| 4 | semi_closed_to_open_700g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 555,548 |
| 4 | semi_closed_to_open_1500g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 566,430 |
| 4 | semi_closed_to_open_2000g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 571,041 |
| 4 | semi_closed_to_submerged | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 566,247 |
| 4 | semi_closed_to_submerged_700g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 561,857 |
| 4 | semi_closed_to_submerged_1500g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 571,571 |
| 4 | semi_closed_to_submerged_2000g | target_not_reached_within_input | - | 2021-11-22 | 0 | 0.00 | nan | 576,223 |
| 5 | conventional_matched | harvested | 2024-02-05 | 2024-03-11 | 6 | 2717.10 | 5.228 | 0 |
| 5 | submerged | harvested | 2024-01-01 | 2024-02-05 | 6 | 2780.92 | 5.188 | 0 |
| 5 | semi_closed | harvested | 2023-12-11 | 2024-01-15 | 6 | 3053.28 | 5.174 | 0 |
| 5 | semi_closed_to_open | harvested | 2024-01-22 | 2024-02-26 | 6 | 2806.55 | 5.195 | 0 |
| 5 | semi_closed_to_open_700g | harvested | 2024-02-05 | 2024-03-11 | 6 | 2795.88 | 5.247 | 0 |
| 5 | semi_closed_to_open_1500g | harvested | 2024-01-22 | 2024-02-26 | 6 | 2846.45 | 5.196 | 0 |
| 5 | semi_closed_to_open_2000g | harvested | 2024-02-12 | 2024-03-18 | 6 | 2872.75 | 5.238 | 0 |
| 5 | semi_closed_to_submerged | harvested | 2024-01-01 | 2024-02-05 | 6 | 2858.90 | 5.165 | 0 |
| 5 | semi_closed_to_submerged_700g | harvested | 2024-01-08 | 2024-02-12 | 6 | 2843.13 | 5.194 | 0 |
| 5 | semi_closed_to_submerged_1500g | harvested | 2024-01-01 | 2024-02-05 | 6 | 2904.36 | 5.187 | 0 |
| 5 | semi_closed_to_submerged_2000g | harvested | 2024-01-08 | 2024-02-12 | 6 | 2895.08 | 5.150 | 0 |

Fish and biomass balances are exported and tested. Mean site weight is fish-number-weighted over remaining fish; after final clearance it retains the last pre-harvest mean for reference only.
details/harvest_events.csv lists each cage collection, its fish count, live biomass, weight and fasting. details/cage_results.csv contains every cage-week, including empty cages. details/weekly_results.csv aggregates the site; cycle_summary.csv reports outcomes.
Rerun python run_harvest_comparison.py to overwrite these outputs. run_manifest.json must say complete. Historical diagnostic outputs remain separate.
Specification and evidence: docs/assumptions/harvesting.md; Word specification revision 0.11, Appendices E-I; docs/assumptions/semi_closed.md.
