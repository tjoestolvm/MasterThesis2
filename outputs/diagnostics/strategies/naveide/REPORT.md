# Naveide full-cycle technology comparison

Shared setup: 600,000 fish in 6 cages.
Conditional unharvested trajectories. Identical initial fish, weight, TGC, FCR and MAB. Background mortality is assumed 2% for semi-closed versus 10% for the others, over 78 weeks. Semi-closed uses 60,000 m3/cage and a 45 kg/m3 density ceiling; others retain 60,806 m3 and 25 kg/m3.
The 1-15 m conventional and 15-30 m submerged uniform exposure bands are provisional scenario choices, not verified fish distributions or cage geometry.
Air access and adequate oxygen are assumed. The 60 m installation requirement is unverified at Naveide; results do not establish feasibility.
No costs, lice population dynamics or parameter sensitivity analysis are included.

| Cycle | Scenario | Weight at fallow (kg) | Survival (%) | Treatment deaths | Biomass (t) | Feed (t) | 5 kg date | First MAB exceedance | Removed episodes |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| 4 | conventional_matched | 4.120 | 90.58 | 11,356 | 2,238.9 | 2,806.7 | Not reached | Not reached | 0 |
| 4 | submerged | 4.218 | 91.61 | 5,076 | 2,318.3 | 2,887.8 | Not reached | Not reached | 5 |
| 4 | semi_closed | 4.144 | 98.50 | 0 | 2,449.1 | 2,965.8 | Not reached | Not reached | 9 |
| 5 | conventional_matched | 5.895 | 85.38 | 23,402 | 3,020.0 | 3,952.1 | 2024-02-05 | Not reached | 0 |
| 5 | submerged | 6.448 | 87.21 | 11,793 | 3,374.1 | 4,376.9 | 2024-01-08 | 2024-03-04 | 10 |
| 5 | semi_closed | 6.882 | 97.81 | 0 | 4,038.4 | 4,984.4 | 2023-12-18 | 2024-01-01 | 20 |

Submerged drops eligible weekly episodes 1,3,5,... and retains 2,4,6,...; numbering restarts each cycle.
Each same-week group is removed intact. With an odd episode count, slightly more than half are removed. Event-record reduction can differ from episode reduction.
The 50% assumption comes from an interview, not a universal literature estimate. Eligibility of known mechanical/thermal/bath records as lice treatments is an explicit export-context assumption; indication is not independently verified. Unknown/mixed-indication episodes are retained.
Removed episodes lose fasting, next-week TGC effects and treatment mortality together. Retained episodes use unchanged coverage and coefficients.
Conventional, submerged and full-cycle semi-closed use the same PreventLice source. Semi-closed assumes a 35 m intake, perfect mixing and removes every eligible lice episode; uncertain/non-lice records remain. No transfer, biological bonus or increased stocking is introduced.
Growth and survival benefits can bring MAB forward. Biomass after a violation is diagnostic and is not an achievable harvest forecast. No partial harvesting is simulated.
Unreached 5 kg dates are not extrapolated beyond observed fallowing. No averaged threshold date is invented.

## Coverage and provenance

Every selected day/depth is required; there is no interpolation or extrapolation. Weekly temperature is the mean of daily uniform-depth means, then the existing growth cap is applied by the engine.
PreventLice is a model-derived environmental source, not observed fish exposure. Its exact export provenance and reference depth mapping need confirmation.
Only complete cycles covered by every scenario are compared. Excluded cycle/scenario pairs are recorded in excluded_cycles.csv.
See ../../../../docs/assumptions/submerged.md and semi_closed.md for evidence and limitations.

## Outputs

Primary files: performance_comparison.png, cycle_summary.csv, REPORT.md and run_manifest.json. Supporting plots, weekly results, deltas, treatment audit and excluded cycles are in details/.
Rerunning python run_strategy_comparison.py overwrites these same named files in this folder; run_manifest.json records status, timestamp, configurations and source hashes.
