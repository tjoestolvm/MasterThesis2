# Model specification — site burden to technology break-even

Status: working specification for the rebuilt thesis framework.

## 1. Purpose

The thesis asks whether predominantly public site characteristics can be used to identify which salmon production strategy is most suitable for a Norwegian marine farming locality.

The rebuilt framework deliberately separates observed data, empirical burden, technology feasibility, technology response and economics. It does **not** use a universal weighted site score and it does **not** rely on the existing endogenous bioeconomic simulator as the main identification strategy.

## 2. Core architecture

```text
PUBLIC SITE DATA
    ↓
OBSERVED CONVENTIONAL BURDEN
    ↓
TECHNICAL / BIOLOGICAL FEASIBILITY
    ↓
REGULATORY FEASIBILITY
    ↓
TECHNOLOGY RESPONSE
    ↓
PRODUCTION PATHWAY
    ↓
ECONOMIC VALUE / BREAK-EVEN
```

The decision object is a **production pathway**, not a technology label in isolation.

## 3. Empirical units

### 3.1 Site-week

The site-week panel preserves timing in BarentsWatch and other time-varying data. It is the canonical intermediate table for lice and treatment burden.

One row = locality × calendar year × week.

The panel retains, where available:
- adult female lice count
- mobile and sessile lice counts
- whether lice were counted
- probable fish presence / absence
- reported lice threshold status
- sea temperature
- treatment-week indicators and treatment categories
- production area identifiers

Treatment rows are **not** assumed to be independent treatment events. BarentsWatch can contain several treatment records for the same locality-week. Until an event-level deduplication rule is supported, the main burden outcomes use treatment weeks, while raw record counts are retained as diagnostics.

### 3.2 Site-year

Primary RQ1 outcomes are constructed at locality × year level from the weekly panel. Candidate outcomes include:
- treatment weeks per 52 fish-active weeks
- non-medicinal treatment weeks per 52 fish-active weeks
- medicinal treatment weeks per 52 fish-active weeks
- adult-female lice mean / median / p90 in counted fish-active weeks
- share of counted weeks above the reported lice threshold
- repeat-treatment burden

This preserves between-year variation while avoiding premature collapse to one 2021–2025 average per locality.

### 3.3 Long-run site profile

A multi-year site profile may be constructed **after** site-year outcomes exist, for use in technology and economic evaluation. The aggregation must therefore be downstream of the empirical burden construction, not applied directly to raw BarentsWatch data.

## 4. RQ1: observed conventional burden

The empirical question is:

> Which publicly observable site characteristics are associated with **lice-related**
> biological and operational burden in conventional Norwegian salmon farming?

**Scope is deliberately narrowed to lice-related burden** (2026-09-17). Salmon lice and
lice treatment are the only burden domain with complete, public, weekly, national,
locality-level coverage across the analysis window. The following are *not* observed at
locality level in the public data and are therefore outside the RQ1 outcome set, and must
be listed as such in the thesis rather than implied:

- mortality, including treatment-induced mortality and handling stress
- standing biomass, stocked numbers and harvest weight, so all burden is
  **unweighted by scale** -- treatment weeks are weeks, not tonne-weeks
- gill health, AGD, winter ulcers and other disease burden
- cleaner-fish **standing stock and mortality** (stocking *is* observable -- see below)

This list concerns **burden outcomes**, not predictors. Several first-order biological
drivers are unavailable as *observed locality-level outcomes* but are perfectly available
as *modelled predictors*: NorKyst-800 carries temperature, current **and salinity** on the
same THREDDS files, so salinity and thermal regime belong in the RQ1 predictor set even
though neither is an observed burden outcome. Oxygen is the genuine exception -- it is in
neither the outcome set nor any national locality-level predictor source, and should be
approached in Phase 3 as a derived treatment-risk composite rather than a measured field.

**Corrected 2026-09-17:** cleaner-fish *stocking* is publicly available per locality-year
from Fiskeridirektoratet (`biostat-utsett02c-flk-rensefisk-lok.csv`, 2019-2025, locality x
month x species; 26.7% of RQ1 locality-years, 46.6% of localities). It is excluded from the
primary adjustment set as a **management response and plausible mediator**, not for lack of
data. Measured *water depth* is likewise available for 89.6% of the population from the
`envreportreg-public` station records, so depth is no longer a gap either.

Stable site characteristics may include depth, current, wave exposure, bathymetry and neighbour geography. Time-varying predictors may include temperature, surrounding production / lice pressure and other variables with suitable coverage.

The analysis should avoid interpreting association as a structural technology effect unless the identification strategy supports it.

## 5. Technology feasibility

For each locality i and technology k, construct a feasibility assessment based on documented physical, biological and regulatory constraints.

Examples:
- submerged: water depth, operating depth environment, current, exposure and equipment constraints
- semi-closed / closed sea-based: intake-water conditions, depth, exposure, power availability where observable, sludge / discharge requirements and operational constraints

Feasibility rules must distinguish:
- hard constraints supported by regulation or technical specification
- expert screening rules
- uncertain / design-dependent conditions

## 6. Regulatory feasibility

Regulation is a feasibility layer, not only a background chapter.

Pathways involving transfer between sea localities must be distinguished from same-locality phase changes. Current-law base case is deterministic; proposed reforms enter only as explicit scenarios.

Regulatory capacity effects such as exception growth and use of down-adjusted capacity must be represented as separate mechanisms rather than one generic regulatory benefit.

## 7. Technology response

Technology effect is represented mechanism by mechanism rather than through one overall technology score.

Examples:
- reduction in treatment burden
- reduction in lice exposure
- treatment-related mortality avoided
- growth / feeding disruption avoided
- environmental decoupling at operating depth

Where evidence does not support a precise site-specific function, use literature- or expert-supported ranges and sensitivity analysis rather than invented precision.

## 8. Production pathways

Initial pathway set:

1. conventional smolt → open → harvest
2. conventional smolt → submerged → harvest
3. purchased post-smolt → open → harvest
4. purchased post-smolt → submerged → harvest
5. closed / semi-closed first phase → open → harvest
6. closed / semi-closed first phase → submerged → harvest

Same-site and cross-site transfer variants are separated if regulatory evidence makes the distinction material.

## 9. Economics

The preferred headline result is the maximum incremental technology cost that can be justified at locality i for pathway p:

```text
C_BE(i,p) = value of avoided biological / operational burden
            + capacity / regulatory value
            - incremental non-technology costs
```

Economic channels may include:
- direct treatment cost avoided
- treatment-related mortality avoided
- growth / feeding disruption avoided
- harvest timing / harvest weight effects
- feed consequences
- capacity effects
- regulatory capacity effects
- transfer costs

### 9.1 Lice burden must not be monetised additively on top of treatment effects

Observed lice level is **already conditioned on** observed treatments: a site with few
lice may have few because it treated often. Valuing "fewer treatments" and "lower lice"
additively therefore double-counts, because the counterfactual lice level under fewer
treatments would be *higher*, not equal. The retired legacy simulator handled this by
construction, through joint lice dynamics and a treatment decision rule. The rebuilt
architecture has no such mechanism and must impose the constraint explicitly.

**Base case (2026-09-17).** The main lice-control benefit of a technology is valued
through:
- avoided treatment cost, and
- treatment-mediated biological consequences (treatment-related mortality, handling
  damage, growth and feeding disruption attributable to the intervention).

The observed lice-level outcome is used for **feasibility, regulatory (traffic-light,
exception growth) and wild-fish externality statements**, and as an RQ1 empirical
outcome. It does **not** enter the base economic case as a separate additive channel.

**This is not a permanent prohibition.** A direct lice-damage channel -- physiological
cost of parasitism itself, distinct from the cost of removing it -- may be added later
**only if** both hold:
1. independent evidence supports a *separable* direct effect at the lice levels actually
   observed (site-year mean adult females is 0.15, p90 0.32), and
2. the counterfactual is defined so the direct channel does not re-count damage already
   attributed to the treatment, growth or mortality channels.

Any such addition requires a dated entry in `docs/REBUILD_DECISIONS.md` recording the
evidence and the counterfactual definition.

Avoid double-counting the same biological improvement through multiple value channels.

The previous model's stocking construction `N ≈ MTB / E[yield per smolt]` is not retained as the core economic architecture because it can mechanically hold expected harvest volume near MTB and overstate turnover advantages.

## 10. Evidence hierarchy

- **A:** directly observed public / site-level data
- **B:** peer-reviewed or authoritative scientific evidence
- **C:** supplier, industry or expert evidence
- **D:** necessary modelling assumption

D-level assumptions should be minimised, clearly flagged and sensitivity-tested.

## 11. Legacy code policy

The existing simulator remains in the repository as historical / robustness code until the rebuilt pipeline is complete. Useful components may be salvaged, including:
- fetchers and data cleaning
- data QA
- block bootstrap / common random numbers where justified
- cost annualisation
- break-even calculations
- sensitivity-analysis patterns

Legacy simulation outputs are not the source of truth for the rebuilt empirical analysis.

## 12. RQ1 specification v1.0 (frozen 2026-09-19)

The authoritative, machine-readable specification is `src/analysis/rq1_prespec.py`
(fingerprint recorded in `docs/PREREGISTRATION_RQ1.md`). This section summarises it;
where they differ, the pre-specification file governs.

**Estimand.** The national between-locality association between observable site
characteristics and lice-related burden under conventional farming, 2021-2025. It is
an observational association, not a causal technology effect.

**Outcomes and estimators.**
- Recorded treatment weeks: Poisson pseudo-maximum likelihood, log link, offset
  `log(n_weeks_fish_reported)`, locality-clustered standard errors.
- Adult-female lice level over counted weeks: Poisson quasi-maximum likelihood, log
  link, analytic weights `n_weeks_lice_counted`, locality-clustered standard errors.

**Core predictors** (primary national model): temperature at 3 m and salinity at 3 m
over ISO weeks 1-40 of the year (linear); log mean current speed at 3 m, 2021-2024
climatology; log nearest-neighbour distance; geometric neighbour-density index. Year
fixed effects. **No production-area fixed effects in the primary model**: they absorb
86.8% of the variance in temperature and so change the estimand to a within-area
association, which is reported separately as a spatially conditioned robustness
specification.

**Model levels.** Core national; physical-site augmented (core plus log measured
depth), estimated only after the core model on the identical depth-complete sample;
NYTEK enriched (core plus depth plus NYTEK 50-year design current, wave, wind and
ice), estimated after the core and core-plus-depth models on the identical
NYTEK-complete sample. The same-sample ladders are mandatory because depth and NYTEK
availability are observably selective.

**Variable descriptions that must not be overstated.** NorKyst summaries come from
systematic weekly temporal sampling -- one day per ISO week, eight 3-hourly
readings -- not continuous weekly coverage. The neighbour-density index uses the
functional form of Aldrin et al. (2013) on great-circle distance and is not calibrated
infection pressure. NYTEK current and wave values are 50-year structural design
extremes, not operating conditions.
