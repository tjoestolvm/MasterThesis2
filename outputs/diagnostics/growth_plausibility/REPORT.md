# Current growth-model plausibility across localities

## Scope and assumptions

This is a conditional consistency check against fallowing, not direct validation of fish growth. All sites use the Skretting 2012 table, audited boundary holding, 150 g initial weight, treatment penalties and eight-cage treatment-coverage assumption. The same model runs through every last active week without harvest/constraint stopping. No coefficients are fitted to these outcomes.

Eight cages are a declared reference scenario, not a claim about each site's infrastructure. The shared full engine is reused, but biomass, fish counts and MAB are deliberately absent from this growth-only report because local stocking and geometry are unknown. This does not fill in or change config/locality_setups.json.

A second diagnostic run removes treatment records to show the contribution of existing treatment penalties. It is an ablation, not a new biological default or causal effect estimate.

## Results

- 10 sites; 46 complete fallow-bracketed active runs.
- 3 isolated 1–3 week episodes remain in all-run outputs. The sensitivity table below omits only these episodes, leaving 43 runs; the remaining runs are not verified cohorts.
- All runs: 21/46 reach 5 kg by fallowing; 16/46 end within 4–6 kg.
- Excluding isolated episodes: 21/43 reach 5 kg; 16/43 end within 4–6 kg.
- The 4–6 kg band is an analyst-selected description around the existing 5 kg reference, not a literature-derived acceptance criterion or observed harvest-weight range.

| Locality | Runs | Duration (weeks) | Weight at fallow: min / median / max (kg) | Reached 5 kg | Within 4–6 kg |
|---|---:|---:|---:|---:|---:|
| Djupevik (10338) | 6 | 42–68 | 2.76 / 4.61 / 6.05 | 2/6 | 3/6 |
| Mortensnes (10794) | 4 | 23–61 | 0.59 / 1.56 / 2.51 | 0/4 | 0/4 |
| Skarvberget (11357) | 3 | 80–104 | 6.00 / 6.59 / 7.83 | 3/3 | 1/3 |
| Naveide (11611) | 4 | 53–83 | 3.93 / 5.43 / 6.95 | 3/4 | 2/4 |
| Kåholmen (12348) | 4 | 61–90 | 4.49 / 5.95 / 8.01 | 2/4 | 2/4 |
| Sauaneset I (13035) | 3 | 33–259 | 2.35 / 5.78 / 1055.56 | 2/3 | 1/3 |
| Rundreimstranda (13612) | 4 | 48–80 | 2.77 / 5.17 / 5.79 | 2/4 | 3/4 |
| Helgeneshamn (13782) | 4 | 47–87 | 2.13 / 3.89 / 5.07 | 1/4 | 2/4 |
| Hestholmen Ø (14136) | 6 | 41–88 | 3.03 / 3.62 / 10.56 | 2/6 | 0/6 |
| Grasholman (32037) | 5 | 66–94 | 4.68 / 6.70 / 7.59 | 4/5 | 2/5 |

## Assessment

The current model gives production-scale endpoint weights for several localities, but the shared 150 g-to-5 kg interpretation is not consistently compatible with the observed active periods. It is a useful benchmark, not an established transferable predictor.

Endpoint differences cannot identify whether temperature response, initial stocking weight, transfer history or activity-period interpretation is wrong. Inspect the generated tables and boundary audit before interpreting site differences. No previous-engine numerical assessment is carried forward.

## Diagnostic checks

- Total treatment records parsed: 331; 13 explicitly mention cage counts, 112 have unrecognised methods, 0 have zero/unknown coverage.
- Across the 43 non-isolated runs, removing treatment penalties increases endpoint weight by a median 0.180 kg (maximum 1.469 kg).
- 433 observed active weeks exceed 14 C (a descriptive reference, not a growth cap); 12 are at least 18 C. The table supplies a size-dependent warm-temperature response up to 20 C; boundary holding outside the table is an assumption.
- 17 replay weeks use interpolated temperatures.

## Interpretation limits

A prediction close to 5 kg at fallowing is compatible with the assumed production history. It is not proof of the growth curve. Low endpoints can arise from stocking larger fish, transfers, early harvest or lower modeled growth. High endpoints can arise from partial harvests, different cohort timing or higher modeled growth. These data cannot distinguish the explanations. Do not tune a separate growth coefficient/stocking weight to each endpoint.

The Hestholmen 2024 large-post-smolt cohort documented in the study protocol is not a complete fallow-bracketed cycle in the present export. Other complete cycles may still have differing stocking strategies. Mortensnes' short cycles remain in the non-isolated subset and should not be assumed to represent 150 g-to-market grow-out.

Every reported threshold date is a weekly end boundary. Unreached dates and timing errors stay missing: there is no extrapolation through fallowing. Timing-error summaries among crossings alone are selection-biased, so endpoint weights and unreached counts are primary.

Files: site_summary.csv and growth_by_locality.png are primary; details/ contains cycle_results.csv (all runs), weekly_growth.csv, benchmark_config.json, endpoint_weights.png and timing_crossings.png. Run `python run_growth_plausibility.py` to reproduce.
