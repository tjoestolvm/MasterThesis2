# RQ1 results synthesis and bridge to Phase 3

Status: 2026-09-19. RQ1 specification v1.0 is frozen (`src/analysis/rq1_prespec.py`,
pre-registration commit 4bf5e02, fingerprint `5203f741c57a975b`), estimated and
reproducibility-reviewed. This document interprets those results. It adds no model,
term or sample. All numbers come from `output/tables/rq1/`. The complete robustness
listing is `output/tables/rq1/robustness_flags.md`, and the decisions behind it are in
`docs/REBUILD_DECISIONS.md`.

## 1. What was estimated

The national **between-locality association** between public site characteristics
and lice-related burden under conventional farming, 2021-2025. Two outcomes:
**recorded treatment weeks** per fish-reported week (Poisson PML with an exposure
offset) and the **adult-female lice level** over counted weeks (weighted Poisson QML).
Both are estimated on 4,196 locality-years at 946 localities, with year fixed effects
and locality-clustered SEs.

The results are observational associations. They are not causal effects of any site
characteristic, and they are not technology effects. A recorded treatment week is a
BarentsWatch record, not a verified treatment. The lice level is the residual level
after control measures, not infection pressure.

## 2. Primary national results (M1)

Rate ratio for a one-SD higher value of each term, with 95% CI. Holm-adjusted p-values
cover the ten headline hypotheses.

| Term (1 SD) | Recorded treatment weeks | Adult-female lice level |
|---|---|---|
| Temperature, 3 m, weeks 1-40 (1.42 °C) | **1.244** [1.188, 1.302], Holm p < 0.001 | **1.154** [1.112, 1.198], Holm p < 0.001 |
| Salinity, 3 m, weeks 1-40 (2.20 psu) | **1.116** [1.062, 1.174], < 0.001 | **1.119** [1.078, 1.161], < 0.001 |
| Current speed, 3 m, log (×1.86 in speed) | **1.054** [1.016, 1.092], 0.023 | **1.033** [1.008, 1.059], 0.033 |
| Nearest-neighbour distance, log (doubling) | 1.009 [0.967, 1.053], 0.683 | **1.035** [1.007, 1.065], 0.033 |
| Neighbour-density index (1.08 index units) | **1.061** [1.015, 1.108], 0.033 | **1.060** [1.028, 1.092], 0.001 |

In natural units, M1 implies about +17% recorded treatment weeks and +11% lice level
per °C, and about +5% for both outcomes per psu of salinity. For treatment weeks the
temperature association is concave (see section 3), so the linear per-°C figure is an
average slope, not a constant effect.

## 3. Classification of the findings

**Robust across specifications.** In every other specification of its outcome that
estimates it (16 for treatment weeks, 14 for lice level), none of these loses its CI
exclusion of 1 or changes sign.
- **Temperature, both outcomes.** It is the largest association. For treatment weeks
  the shape is concave (spline nonlinear term p < 0.001, not confirmatory): the
  association rises steeply up to about 9.6 °C, peaks at a rate ratio of about 1.04
  near 10.4 °C (relative to 9.6 °C), and its CI includes 1 above that. The lice
  association is close to linear. With production-area FE (M2) the treatment
  estimate is larger (1.321), but that is the within-area estimand.
- **Salinity, both outcomes.** Higher surface salinity goes with more burden;
  equivalently, fresher surface water goes with less. Replacing salinity with
  stratification (R2) gives the consistent direction: 0.899 [0.858, 0.942] per SD for
  treatment and 0.913 [0.883, 0.945] for lice, so more stratified sites have less
  burden.
- **Neighbour-density index, lice level.** No flag in any comparison.

**Directionally consistent but specification-sensitive.** The point estimate keeps
the same side of 1 in nearly every specification, but the CI includes 1 in several.
- **Current speed, both outcomes.** Treatment weeks: loses significance in M2, R1
  (spline), R6 2024-2025 and all three NYTEK-sample models. Its point estimate is
  above 1 everywhere except M4c (0.984), where it changes sign, including against
  its same-sample core M4a (1.026). Lice level: loses significance in the NYTEK sample (M4a-M4c,
  attenuated by half or more) and at exposure ≥ 26 weeks.
- **Neighbour-density index, treatment weeks.** Above 1 in every model, but the CI
  includes 1 in the NYTEK sample, without special-purpose localities (R4), and under
  Conley 50 km spatial SEs (R7: 1.061 [0.974, 1.155]). The Conley SE is 1.94 times the
  clustered SE, so spatial correlation among neighbouring farms is material for this
  term.
- **Nearest-neighbour distance, lice level.** Above 1 in every model, but the CI
  includes 1 in the NYTEK sample and with unweighted QML (R3). The sign runs against a
  simple proximity-transmission expectation, since greater distance goes with slightly
  more lice. Because the density index is also in the model, this is the association
  with isolation from the single nearest farm at a given overall neighbour density. No
  mechanism is claimed.
- **Measured depth, treatment weeks** (augmented model only). 1.076 [1.022, 1.134]
  per SD of log depth (×1.77 in depth) on the depth sample, but 1.045 [0.962, 1.135]
  and 1.041 [0.955, 1.134] on the NYTEK sample. Depth has no robustness
  specification of its own.

**Weak or null.**
- Nearest-neighbour distance and treatment weeks: 1.009 [0.967, 1.053]. Null
  throughout; the sign changes in six specifications are fluctuations around 1.
- Measured depth and lice level: 1.014 [0.985, 1.044]. Null.
- NYTEK design current at 15 m: 1.045 [0.994, 1.099] for treatment and 0.996
  [0.966, 1.027] for lice. NYTEK design ice (log): 1.066 [0.994, 1.143] and 0.996
  [0.964, 1.029]. Both null.
- Single non-confirmatory estimates, from M4c only (453 localities) and never
  robustness-tested, so weak evidence either way:
  - design wind with treatment weeks, 1.116 [1.045, 1.191];
  - design wave height with lice level, 1.041 [1.007, 1.076];
  - design wave height with treatment weeks, 1.019 [0.970, 1.071] (null);
  - design wind with lice level, 0.979 [0.940, 1.020] (null).

## 4. Robustness caveats for the sensitive terms

- **Current.** The treatment-weeks association does not survive production-area FE,
  the spline temperature form, or the post-2024 period. After 2024 the treatment
  reporting regime changed, so R6 mixes a real period difference with a measurement
  change. In the NYTEK sample, adding depth and the NYTEK terms flips its sign.
  NYTEK 15 m design current correlates with the 3 m climatology (Spearman 0.34), so
  the two may share variation. Current is measured at 3 m, from systematic weekly
  sampling, as a 2021-2024 climatology. It is not current at operating depth.
- **Neighbour-density index.** It is a geometric index on great-circle distance using
  the Aldrin et al. (2013) functional form. It is not calibrated infection pressure,
  and it ignores seaway distance, hydrodynamic connectivity and neighbour biomass. For
  treatment weeks it depends on spatial inference (R7), on the special-purpose
  localities (R4 removes 1,143 of 4,196 locality-years) and on the NYTEK sample. The
  lice association is the robust one.
- **Nearest-neighbour distance.** Null for treatment weeks. Positive but fragile for
  lice, with a sign that is not readily explained. It should not be carried into
  Phase 3 as a mechanism.
- **Depth.** Positive for treatment weeks on the depth sample only, and not
  distinguishable from 1 on the smaller NYTEK sample. The depth-complete subsample is
  itself selective (SMD +0.342 on treatment rate). The value is the median of B-survey
  station depths, which is not the depth under the cage footprint. It is null for lice.
  Depth matters for Phase 3 as a physical prerequisite, not because of this
  association.
- **NYTEK terms, generally.** They are available for 453 of 946 localities. They are
  50-year structural design extremes, not operating conditions, and they are estimated
  in one model only.

## 5. Why the pseudo-R² is low, and why that is expected

The deviance pseudo-R² is 0.084 for treatment weeks and 0.087 for lice level in M1.
It rises to 0.155 and 0.117 with production-area FE, and to 0.114 and 0.094 in the
NYTEK-enriched model. This does not undermine the associations:

- The site-characteristic model is built to identify **systematic associations
  between public site characteristics and burden**. It does not try to explain every
  farm-year. Most v1.0 terms are stable site properties.
- A large part of burden variation is within a locality over time. In Phase 2 the
  between-locality ICC of the treatment rate was about 0.31-0.40, depending on the
  exposure threshold. Year-to-year variation within a locality is dominated by the
  roughly 2-year production cycle: adjacent years show a weak lag-1 but strong lag-2
  correlation. The ICC is a diagnostic, not a ceiling on explanatory power.
- Deliberately excluded drivers include:
  - cycle phase and stocking time, fish size and biomass;
  - cleaner-fish use and treatment strategy;
  - operator practice;
  - year-specific infection pressure from neighbouring biomass.

  Some of these are management responses and some are downstream of burden (see the
  v1.0 exclusions).
- Both outcomes are noisy measures. Lice counts come from small, self-reported
  samples, and treatment records are administrative. Both models remain overdispersed
  (Pearson dispersion 2.4 and 2.0).
- A pseudo-R² from a quasi-likelihood count model is not comparable to an OLS R², and
  it does not measure whether an association is systematic. The CIs do that.

For the thesis, RQ1 establishes **which observable site characteristics shift
expected conventional burden, and by roughly how much**. It does not provide a
farm-level burden forecast.

## 6. Mechanism bridge to Phase 3

Evidence grades follow `docs/MODEL_SPEC.md`: A observed, B peer-reviewed or
authoritative, C industry or expert, D modelling assumption.

Depth, wind and waves can be weak or null as RQ1 burden predictors and still be
important engineering feasibility variables. The two roles are independent: an RQ1
null says nothing about whether a site is buildable.

The citations were checked on 2026-09-19. Bibliographic details were confirmed
through Crossref, Europe PMC, Semantic Scholar and the Zenodo API. Most findings come
from abstracts, because publisher full texts could not be opened. The record and the
access level of each source are in `docs/evidence/literature/bridge_mechanisms.md`.
Any number from these sources still has to be checked against the full text.

| Site characteristic | RQ1 association (v1.0) | Plausible mechanism (grade) | Technology relevance | Evidence still required |
|---|---|---|---|---|
| **Temperature** | Robust, both outcomes. Concave for treatment weeks | Lice stage development times shorten with temperature (B: Stien et al. 2005; Samsing et al. 2016, tested 3-20 °C). "More generations per season" is our derivation. Samsing et al. report a non-linear temperature dependence, which is consistent with the concave treatment-weeks shape; that link is our interpretation | Submerged and deep-intake systems use water from below 3 m, which is cooler in summer but can be warmer in winter. With deep intake, semi-closed and closed systems experience intake-depth rather than surface temperature. Summer heat is also a welfare risk (C: ScaleAQ) | Temperature at operating and intake depth for every locality (NorKyst has it; only 3 m and 15 m are extracted so far). Welfare limits at high temperature |
| **Salinity / stratification** | Robust, both outcomes: fresher surface, less burden | Copepodid survival is severely compromised below 29 ppt, and copepodids avoid water below 27 ppt (B: Bricknell et al. 2006). In salinity steps, larvae aggregate at or just below the halocline; avoidance is strong in nauplii and graded in copepodids (B: Crosbie et al. 2019) | Two-sided. A brackish surface layer already protects surface cages. **Depth-based lice technology gives a reduced or no benefit where the halocline lies at or below the depth the fish occupy** (B: Samsing et al. 2016, *Prev Vet Med*; Oppedal et al. 2019, field: a 76% reduction at a coastal site with a weak halocline, none at a fjord site with a strong one). That evidence comes from snorkels and depth barriers, so applying it to submerged cages is a close extrapolation. That a deep cage meets *more* lice than a surface cage is not shown (D). Deep intake draws saline water | Vertical salinity profile per locality (NorKyst at 25 m and 50 m, approved). Halocline depth against the admissible cage and intake depths. The PreventLice Zenodo v1.0 profiles are CC BY 4.0 |
| **Current speed** | Positive but specification-sensitive; one sign change | **Hydrodynamic transport of lice larvae is an established mechanism.** Larvae are regularly transported tens of kilometres (B: Asplin et al. 2014), and dispersal depends on their vertical behaviour (B: Johnsen et al. 2014). **The sign of the local current-burden relationship is unresolved.** No study found shows a site-dependent sign, so site dependence is our hypothesis (D). In the laboratory, copepodid attachment peaks at moderate velocity rather than rising or falling steadily (B: Samsing et al. 2015). Aldrin et al. (2013) state that their seaway-distance kernel does not model hydrodynamics | Strong current loads moorings, deforms nets and bags (loss of volume), limits flexible semi-closed bags, and sets swimming-capacity limits for fish. It also supplies oxygen to open and submerged cages | Current at operating depth. Engineering limits by design type (NS 9415 / NYTEK23 dimensioning; supplier specifications). Swimming-capacity evidence. Site-specific connectivity, for the sign |
| **Neighbour density** | Robust for lice; sensitive for treatment weeks (spatial SE, R4, NYTEK sample) | Farm-to-farm transmission decays steeply with seaway distance and rises with the number of fish at neighbouring farms. In that model 28% of expected abundance came from neighbouring farms and 66% from within-farm infection (B: Aldrin et al. 2013). Neighbour biomass density is associated with both lice counts and control effort (B: Jansen et al. 2012). Our index is geometric only | External pressure is highest in dense areas. Controlled barriers and intake design can reduce lice exposure, **depending on water-exchange design and intake depth**. Example: one floating enclosure with a 25 m intake stayed essentially free of lice over three years, with no control cages (B: Nilsen et al. 2017). Submerged cages with air domes reduced infestation but raised production and welfare challenges (B: Warren-Myers et al. 2022; abstract not accessed) | Hydrodynamic connectivity or seaway-distance infection pressure (HI model, PreventLice) instead of the geometric index, needed for Phase 5 response rather than feasibility. Evidence on how each design's water exchange affects inbound exposure and outbound emission |
| **Depth** | Treatment weeks: positive on the depth sample, not on the NYTEK sample. Lice: null | No established burden mechanism (D). Depth may proxy site type or scale | **A physical prerequisite**: clearance for submerged operation and room for deep intake. Expert screening puts submerged at about 60 m minimum and about 80 m comfortable (C: ScaleAQ), and intake depth at about 30 m (C) | Depth under the cage footprint (bathymetry, not survey stations). Clearance requirements by technology from engineering and supplier documentation (C), triangulated. Whether the C-grade values are hard limits or screening rules |
| **Wave exposure (NYTEK design Hs)** | Lice: single estimate, 1.041 [1.007, 1.076]. Treatment weeks: null | Hypothesis (D): exposed coastal sites are more saline and better mixed, with wider larval connectivity | The primary structural constraint for closed and semi-closed units. Supplier ratings are Hs 2.0-3.0 m, with the return period mostly unstated (C), and the ScaleAQ screening concern is about 2-2.5 m (C). For submerged designs the load reduction **depends on the design**: fully submersible structures lower everything (Atlantis), while Nautilus-type designs keep the collar at the surface, so collar wave loads remain (C) | Operating as well as design wave climate for all localities (NYTEK covers about half; the NORA3 wave hindcast is a candidate public source). Wave limits by technology from engineering and supplier sources |
| **Wind (NYTEK design wind)** | Treatment weeks: single estimate, 1.116 [1.045, 1.191]. Lice: null | Hypothesis (D): wind mixing erodes the brackish surface layer and drives surface advection of larvae. Weather also constrains operations | The fish in submerged cages are removed from surface weather, but any surface collar still carries it. Closed and semi-closed operation needs service-vessel access and weather windows. Wind loads surface structures | Operating wind climate and weather-window statistics (candidate: NORA3). Operational access requirements by technology |
| *Ice (NYTEK design ice)* | Null | None expected | A surface-structure load. Whether submergence avoids it depends on the design: a surface collar (Nautilus type) stays exposed. No public ice rating was found for any alternative | Ice exposure for non-NYTEK sites where relevant; ice ratings by design |

What Phase 3 takes from RQ1:
- Temperature and salinity are the robust, mechanism-backed site characteristics.
  Salinity also cuts against the submergence benefit at stratified sites.
- Neighbour density is robust for lice but needs a connectivity measure before it can
  inform technology response.
- Current matters through an established transport mechanism whose local sign is
  unresolved, and through engineering and swimming-capacity limits.
- Depth, waves and wind matter for Phase 3 mainly as **engineering feasibility
  conditions**, whatever their RQ1 associations.

Phase 3 needs all of these **across the admissible cage operating depths and
intake-water depths, and as operating climate**, not the 3 m values or design extremes
RQ1 used. The Phase 3 scope is locked to submerged, semi-closed and closed sea-based
alternatives against the open-cage baseline (`docs/PHASE3_WORKPLAN.md`).
