# RQ1 pre-registration — specification v1.0

| | |
|---|---|
| Frozen | 2026-09-19 |
| Specification version | **1.0** |
| Machine-readable specification | `src/analysis/rq1_prespec.py` |
| **Specification fingerprint** | **`5203f741c57a975b`** |
| Status at freeze | No RQ1 outcome regression had been estimated |

This file and `src/analysis/rq1_prespec.py` are committed together, in a commit that
touches nothing else, before any estimation code is written or run. The commit hash
of that commit is the one to quote in the thesis. The estimation script recomputes the
fingerprint from `rq1_prespec.py` and refuses to run if it does not equal the value
above.

## What is being estimated

The national **between-locality association** between observable site characteristics
and lice-related burden under conventional Norwegian salmon farming, 2021-2025. It is
an observational association. It is not a causal effect of any site characteristic,
and it is not a technology effect.

## Population and samples

- Population: the locality-year RQ1 frame from `data/processed/population_frame.csv`
  (4,877 locality-years, 1,013 localities).
- Eligibility: treatment outcome — at least one fish-reported week; lice outcome — at
  least one lice-counted week.
- `base`: eligible and all core terms observed. Localities **11684, 11689 and 12215**
  have no valid NorKyst wet cell and are excluded from every model with NorKyst terms
  (3 of 1,013). Not imputed.
- `depth`: `base` with measured depth observed.
- `nytek`: `depth` with all four NYTEK terms observed after the plausibility rule.

## Outcomes and estimators

| Outcome | Estimator | Exposure | SE |
|---|---|---|---|
| Recorded treatment weeks `n_trtrec_weeks_fish` | Poisson PML, log link | offset `log(n_weeks_fish_reported)` | clustered by locality |
| Adult-female lice level `lice_af_mean_counted` | Poisson QML, log link | analytic weights `n_weeks_lice_counted` | clustered by locality |

A zero treatment count means no BarentsWatch treatment record, not that no treatment
occurred. The lice level is a post-control residual level, not infection pressure.

## Terms

| Term | Construction | Form |
|---|---|---|
| `temp` | temperature at 3 m, ISO weeks 1-40 of the year | linear |
| `sal` | salinity at 3 m, ISO weeks 1-40 of the year | linear |
| `log_curr` | mean current speed at 3 m, mean(\|v\|), 2021-2024 climatology | log |
| `log_nn` | distance to nearest registered marine commercial salmon locality that year | log |
| `kernel` | geometric neighbour-density index, Σ exp(−0.618·d^0.568), great-circle | linear |
| `log_depth` | locality median of per-report median measured station depth | log |
| `design_curr15` | NYTEK 50-year design current at 15 m | linear |
| `design_hs` | NYTEK 50-year design significant wave height | linear |
| `design_wind` | NYTEK 50-year design wind | linear |
| `log1p_ice` | NYTEK design ice thickness | log1p |

NorKyst terms come from **systematic weekly temporal sampling** — one day per ISO week,
eight 3-hourly readings — not from continuous weekly coverage. The neighbour index uses
the Aldrin et al. (2013) functional form on great-circle distance and is **not**
calibrated infection pressure. NYTEK current and wave terms are structural design
extremes, not operating conditions.

**Plausibility rule (~~set before any outcome was examined~~ set before any outcome regression and without examining outcomes against NYTEK values; see Corrections):** NYTEK design current
equal to 0, design wave height equal to 0 and design wind below 10 m/s are physically
impossible for a 50-year extreme and are set to missing (8, 11 and 1 localities).

## Models

Fitted for both outcomes unless stated. Year fixed effects in every model.

| ID | Terms | Sample | Role |
|---|---|---|---|
| M1 | core | base | **primary national** |
| M2 | core + production-area FE | base | spatially conditioned robustness — a different estimand |
| M3a | core | depth | same-sample core |
| M3b | core + depth | depth | physical-site augmented |
| M4a | core | nytek | same-sample core |
| M4b | core + depth | nytek | same-sample core + depth |
| M4c | core + depth + NYTEK | nytek | NYTEK enriched |
| R1 | core, temperature as 3-knot restricted cubic spline | base | functional form |
| R2 | core, stratification replacing salinity | base | functional form |
| R3 | core; NB2 (treatment) / unweighted QML (lice) | base | estimator |
| R4 | core | base without special-purpose localities | sample |
| R5 | core | base with exposure ≥ 4, ≥ 13, ≥ 26 weeks | sample |
| R6 | core | base, 2021-2023 and 2024-2025 separately | period (treatment only) |
| R7 | core, Conley spatial HAC, Bartlett, 50 km | base | inference |

Core = `temp`, `sal`, `log_curr`, `log_nn`, `kernel`.

Production-area fixed effects absorb 86.8% of the variance in temperature. M2 therefore
estimates the within-area association and is reported as such, never as a refinement of M1.

## Inference and reporting

- Effect sizes: rate ratios for a one-SD increase in each term as entered, with 95%
  confidence intervals. SDs are computed once on the M1 sample of each outcome and
  applied to every model of that outcome.
- Multiplicity: Holm step-down control of family-wise error at 0.05 across **ten**
  headline hypotheses — the five core coefficients in M1, for each of the two outcomes.
  Every other estimate is reported with unadjusted confidence intervals and labelled
  not confirmatory.
- Estimator divergence between PPML and NB2 is shown, never resolved by picking one.
- Effect sizes and confidence intervals carry the interpretation.

## Excluded from v1.0

Production-area FE in the primary model; stratification alongside salinity; the
share of sampled days below 25 or 30; present-day MTB and MTB-weighted neighbour terms;
cleaner-fish stocking; operator identity; traffic-light colour; `hard_bottom_share`;
PreventLice copepodid density and profile depth; HI infection pressure; NYTEK
equipment state; realised production intensity; sessile lice. Reasons are recorded in
`docs/REBUILD_DECISIONS.md`.

## Corrections

Corrections to the wording of this document that do not change the specification.
Append only; the original wording stays visible, struck through.

**2026-09-19 — What outcome information had been seen before the freeze.** The
plausibility rule was described as "set before any outcome was examined". That was
inaccurate. Before this document was committed, the following outcome information had
been seen: univariate outcome distributions, reliability and ICC (2026-09-17); outcome
means by production area (2026-09-17), a coarse view of the geographic gradient,
seen before the decisions to omit production-area fixed effects from the primary
model and to enter temperature linearly; and outcome means by data availability --
SMDs for treatment rate and lice level between localities with and without measured
depth (+0.342, +0.130) and complete NYTEK records (-0.022, +0.028) (2026-09-19,
commit 53bfb2b). The plausibility screen itself used NYTEK values only. No outcome
regression and no tabulation or correlation of an outcome against any v1.0 predictor
value was run before the freeze, as far as the committed record and a search of the
working-session log show. Full detail: `docs/REBUILD_DECISIONS.md`, entry "Correction:
outcome information seen before the freeze". The comment in `rq1_prespec.py` is left
unchanged so the pre-registration commit does not move; this entry supersedes it.
Specification and fingerprint unchanged.

## Deviations

Append only. Each entry: date, what changed, why, new specification version and
fingerprint, and whether any result had been seen when the change was decided.

*None.*
