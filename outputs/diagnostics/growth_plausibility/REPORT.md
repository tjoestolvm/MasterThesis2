# Current growth-model plausibility across localities

## Scope and assumptions

This is a conditional consistency check against fallowing, not direct validation of fish growth. All sites use the unchanged TGC 2.5, 14 C cap, 150 g initial weight, treatment penalties and eight-cage treatment-coverage assumption. The same model runs through every last active week without harvest/constraint stopping. No coefficients are fitted to these outcomes.

Eight cages are a declared reference scenario, not a claim about each site's infrastructure. The shared full engine is reused, but biomass, fish counts and MAB are deliberately absent from this growth-only report because local stocking and geometry are unknown. This does not fill in or change config/locality_setups.json.

A second diagnostic run removes treatment records to show the contribution of existing treatment penalties. It is an ablation, not a new biological default or causal effect estimate.

## Results

- 9 sites; 43 complete fallow-bracketed active runs.
- 3 isolated 1–3 week episodes remain in all-run outputs. The sensitivity table below omits only these episodes, leaving 40 runs; the remaining runs are not verified cohorts.
- All runs: 11/43 reach 5 kg by fallowing; 12/43 end within 4–6 kg.
- Excluding isolated episodes: 11/40 reach 5 kg; 12/40 end within 4–6 kg.
- The 4–6 kg band is an analyst-selected description around the existing 5 kg reference, not a literature-derived acceptance criterion or observed harvest-weight range.

| Locality | Runs | Duration (weeks) | Weight at fallow: min / median / max (kg) | Reached 5 kg | Within 4–6 kg |
|---|---:|---:|---:|---:|---:|
| Djupevik (10338) | 6 | 42–68 | 2.10 / 3.72 / 5.24 | 1/6 | 2/6 |
| Mortensnes (10794) | 4 | 23–61 | 0.46 / 1.11 / 1.86 | 0/4 | 0/4 |
| Skarvberget (11357) | 3 | 80–104 | 4.85 / 5.87 / 6.43 | 2/3 | 2/3 |
| Naveide (11611) | 4 | 53–83 | 3.20 / 4.67 / 5.99 | 1/4 | 3/4 |
| Kåholmen (12348) | 4 | 61–90 | 3.56 / 4.80 / 6.54 | 2/4 | 1/4 |
| Rundreimstranda (13612) | 4 | 48–80 | 2.06 / 4.18 / 4.89 | 0/4 | 2/4 |
| Helgeneshamn (13782) | 4 | 47–87 | 1.49 / 2.93 / 3.98 | 0/4 | 0/4 |
| Hestholmen Ø (14136) | 6 | 41–88 | 2.33 / 2.84 / 9.65 | 2/6 | 0/6 |
| Grasholman (32037) | 5 | 66–94 | 3.81 / 5.58 / 6.37 | 3/5 | 2/5 |

## Assessment

The current model gives production-scale endpoint weights for several localities, but the shared 150 g-to-5 kg interpretation is not consistently compatible with the observed active periods. It is a useful benchmark, not an established transferable predictor.

Mortensnes has low predictions even in its 60–61 week runs (about 1.57–1.86 kg); removing treatment penalties only raises these to about 1.64–1.93 kg. Excessive modeled treatment losses therefore do not explain that discrepancy. Hestholmen spans about 2.33–9.65 kg, so one blanket increase in growth would worsen the already high endpoints. Stocking/transfer/harvest interpretation and temperature response need to be investigated separately; endpoint agreement cannot identify which assumption is wrong.

Prioritise checking whether each active run represents a full grow-out cohort, especially the shorter northern periods. Then compare a literature-specified temperature response against this fixed benchmark. Adding high-temperature suppression alone cannot resolve low predictions at cold sites. Do not calibrate a universal growth increase from these timing mismatches.

## Diagnostic checks

- Total treatment records parsed: 294; 13 explicitly mention cage counts, 86 have unrecognised methods, 0 have zero/unknown coverage.
- Across the 40 non-isolated runs, removing treatment penalties increases endpoint weight by a median 0.171 kg (maximum 1.361 kg).
- 330 observed active weeks exceed the 14 C cap; 11 are at least 18 C. The current model flattens temperature effects there; it does not model heat suppression.
- 16 replay weeks use interpolated temperatures.

## Interpretation limits

A prediction close to 5 kg at fallowing is compatible with the assumed production history. It is not proof of the growth curve. Low endpoints can arise from stocking larger fish, transfers, early harvest or lower modeled growth. High endpoints can arise from partial harvests, different cohort timing or higher modeled growth. These data cannot distinguish the explanations. Do not tune a separate TGC/stocking weight to each endpoint.

The Hestholmen 2024 large-post-smolt cohort documented in the study protocol is not a complete fallow-bracketed cycle in the present export. Other complete cycles may still have differing stocking strategies. Mortensnes' short cycles remain in the non-isolated subset and should not be assumed to represent 150 g-to-market grow-out.

Every reported threshold date is a weekly end boundary. Unreached dates and timing errors stay missing: there is no extrapolation through fallowing. Timing-error summaries among crossings alone are selection-biased, so endpoint weights and unreached counts are primary.

Files: site_summary.csv and growth_by_locality.png are primary; details/ contains cycle_results.csv (all runs), weekly_growth.csv, benchmark_config.json, endpoint_weights.png and timing_crossings.png. Run `python run_growth_plausibility.py` to reproduce.
