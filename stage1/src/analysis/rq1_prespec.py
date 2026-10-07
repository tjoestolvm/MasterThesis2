"""
RQ1 specification v1.0 -- the machine-readable pre-registration.

Frozen 2026-09-19, before any outcome regression was estimated. The estimation
script (`src/analysis/rq1_estimate.py`) imports this module, verifies the
specification fingerprint against the value recorded in
`docs/PREREGISTRATION_RQ1.md`, and fits exactly the models listed here --
nothing more, nothing selected by significance.

Changing anything in this file changes SPEC_FINGERPRINT. A change requires, in
this order: stopping, a dated deviation entry in `docs/PREREGISTRATION_RQ1.md`
stating the reason, a new SPEC_VERSION, and a separate commit. Deviations are
appended, never edited away.

Estimand
--------
The national between-locality association between observable site
characteristics and lice-related burden under conventional farming, 2021-2025.
It is an observational association, not a causal technology effect. Stable site
characteristics are identified cross-sectionally; the "year-specific"
environmental terms are 95-97% between-site in variance, so year fixed effects
leave them identified mostly from differences between sites as well.

The primary model has year fixed effects and NO production-area fixed effects.
Production-area fixed effects absorb 86.8% of the variance in temperature, so the
production-area model is a different estimand -- the within-area association --
and is reported as an explicitly labelled spatially conditioned robustness
specification, not as a better version of the same thing.
"""

from __future__ import annotations

import hashlib
import json

SPEC_VERSION = "1.0"
FROZEN_ON = "2026-09-19"

# ---------------------------------------------------------------------------
# outcomes
# ---------------------------------------------------------------------------
OUTCOMES = {
    "treat": dict(
        label="Recorded treatment weeks",
        y="n_trtrec_weeks_fish",
        exposure="n_weeks_fish_reported",
        eligibility="eligible_burden_rate",
        family="poisson",           # PPML: consistent for E[y|x] under any variance
        link="log",
        offset="log(exposure)",
        weights=None,
        note=("A zero means no BarentsWatch treatment record, not that no treatment "
              "occurred. Effect sizes are rate ratios on treatment weeks per "
              "fish-reported week."),
    ),
    "lice": dict(
        label="Adult-female lice level",
        y="lice_af_mean_counted",
        exposure="n_weeks_lice_counted",
        eligibility="eligible_lice_level",
        family="poisson",           # quasi-ML on a non-negative continuous mean
        link="log",
        offset=None,
        weights="n_weeks_lice_counted",   # analytic (variance) weights
        note=("Post-control residual level over counted weeks; not infection "
              "pressure and not a farmed-fish welfare measure."),
    ),
}

# ---------------------------------------------------------------------------
# predictor terms: name -> (source column, transform, unit, description)
# ---------------------------------------------------------------------------
TERMS = {
    "temp": ("temp3_mean_w1_40", "identity", "deg C",
             "Mean temperature at 3 m over ISO weeks 1-40 of the year, from "
             "systematic weekly temporal sampling of NorKyst-800 (one day per "
             "ISO week, eight 3-hourly readings)."),
    "sal": ("sal3_mean_w1_40", "identity", "psu",
            "Mean salinity at 3 m over ISO weeks 1-40, same sampling."),
    "log_curr": ("curr3_mean_clim", "log", "log m/s",
                 "Log of mean current speed at 3 m, mean(|v|) from hourly "
                 "readings, 2021-2024 climatology of the sampled days."),
    "log_nn": ("nn_dist_km", "log", "log km",
               "Log great-circle distance to the nearest other marine commercial "
               "salmon Matfisk locality registered that year."),
    "kernel": ("nbr_kernel", "identity", "index",
               "Geometric neighbour-density index: sum over other registered "
               "localities of exp(-0.618 d^0.568), the functional form of "
               "Aldrin et al. (2013), evaluated on great-circle distance. NOT "
               "calibrated infection pressure: the published kernel is defined "
               "on seaway distance."),
    "log_depth": ("depth_median", "log", "log m",
                  "Log locality median of per-report median measured station "
                  "depth from environmental B surveys."),
    "design_curr15": ("current_15m_50y", "identity", "m/s",
                      "NYTEK 50-year design current at 15 m. A structural design "
                      "extreme, not operating current."),
    "design_hs": ("hs_wind_50y", "identity", "m",
                  "NYTEK 50-year design significant wave height (wind sea)."),
    "design_wind": ("wind_50y", "identity", "m/s",
                    "NYTEK 50-year design wind speed."),
    "log1p_ice": ("ice_thickness_mm", "log1p", "log(1+mm)",
                  "NYTEK design ice thickness; zeros are real ice-free sites."),
    # robustness-only terms
    "log1p_strat": ("strat_s15_minus_s3_w1_40", "log1p", "log(1+psu)",
                    "Stratification S15 - S3 over weeks 1-40 (positive = fresher "
                    "surface). Robustness replacement for `sal` only; never both."),
}

# Physically impossible NYTEK design values, set to missing BEFORE any outcome
# was examined (screened 2026-09-19): a 50-year design extreme cannot be zero,
# and a 50-year design wind below 10 m/s is impossible on this coast (1st
# percentile 26 m/s). Affects 8, 11 and 1 localities respectively.
PLAUSIBILITY_RULES = {
    "current_15m_50y": "value > 0",
    "hs_wind_50y": "value > 0",
    "wind_50y": "value >= 10",
}

CORE = ["temp", "sal", "log_curr", "log_nn", "kernel"]
DEPTH = ["log_depth"]
NYTEK = ["design_curr15", "design_hs", "design_wind", "log1p_ice"]

# NorKyst has no valid wet cell within five grid steps for these localities.
# Excluded from every model requiring NorKyst terms; not imputed.
NORKYST_UNRESOLVED = [11684, 11689, 12215]

# ---------------------------------------------------------------------------
# samples: every sample is `base` further restricted
# ---------------------------------------------------------------------------
SAMPLES = {
    "base": "in_rq1_population & eligibility & all CORE terms non-missing",
    "depth": "base & log_depth non-missing",
    "nytek": "depth & all NYTEK terms non-missing after PLAUSIBILITY_RULES",
}

# ---------------------------------------------------------------------------
# models -- fitted for BOTH outcomes unless `outcomes` says otherwise
# ---------------------------------------------------------------------------
MODELS = [
    # primary and spatially conditioned robustness
    dict(id="M1_primary_national", terms=CORE, fe=["year"], sample="base",
         role="primary"),
    dict(id="M2_po_fe", terms=CORE, fe=["year", "production_area"], sample="base",
         role="spatially conditioned robustness (different estimand)"),
    # physical-site ladder, identical sample
    dict(id="M3a_depth_core", terms=CORE, fe=["year"], sample="depth",
         role="same-sample core for the depth model"),
    dict(id="M3b_depth_augmented", terms=CORE + DEPTH, fe=["year"], sample="depth",
         role="physical-site augmented"),
    # NYTEK ladder, identical sample
    dict(id="M4a_nytek_core", terms=CORE, fe=["year"], sample="nytek",
         role="same-sample core for the NYTEK model"),
    dict(id="M4b_nytek_core_depth", terms=CORE + DEPTH, fe=["year"], sample="nytek",
         role="same-sample core plus depth"),
    dict(id="M4c_nytek_enriched", terms=CORE + DEPTH + NYTEK, fe=["year"],
         sample="nytek", role="NYTEK enriched"),
    # pre-specified robustness, all on the M1 sample unless stated
    dict(id="R1_temp_spline", terms=["temp_rcs3"] + CORE[1:], fe=["year"],
         sample="base", role="functional form: restricted cubic spline in temp, "
         "3 knots at the 10th/50th/90th percentiles of the M1 sample"),
    dict(id="R2_stratification", terms=["temp", "log1p_strat"] + CORE[2:],
         fe=["year"], sample="base",
         role="functional form: stratification replaces salinity"),
    dict(id="R3_estimator", terms=CORE, fe=["year"], sample="base",
         role="estimator: NB2 for treat; unweighted quasi-ML for lice"),
    dict(id="R4_excl_special_purpose", terms=CORE, fe=["year"],
         sample="base & ~is_special_purpose", role="sample: special-purpose excluded"),
    dict(id="R5_exposure_ge4", terms=CORE, fe=["year"], sample="base & exposure>=4",
         role="sample: exposure threshold"),
    dict(id="R5_exposure_ge13", terms=CORE, fe=["year"], sample="base & exposure>=13",
         role="sample: exposure threshold"),
    dict(id="R5_exposure_ge26", terms=CORE, fe=["year"], sample="base & exposure>=26",
         role="sample: exposure threshold"),
    dict(id="R6_period_2021_2023", terms=CORE, fe=["year"],
         sample="base & iso_year<=2023", outcomes=["treat"],
         role="period: before the 2024 treatment-reporting change"),
    dict(id="R6_period_2024_2025", terms=CORE, fe=["year"],
         sample="base & iso_year>=2024", outcomes=["treat"],
         role="period: after the 2024 treatment-reporting change"),
    dict(id="R7_conley50", terms=CORE, fe=["year"], sample="base",
         role="inference: Conley spatial HAC, Bartlett kernel, 50 km cutoff"),
]

# ---------------------------------------------------------------------------
# inference
# ---------------------------------------------------------------------------
INFERENCE = dict(
    se="cluster-robust by locality (site_nr); Conley 50 km in R7 only",
    ci=0.95,
    effect_size=("rate ratio for a one-SD increase in the term as entered; SDs "
                 "computed once on the M1 sample of each outcome and applied to "
                 "every model of that outcome, so coefficients are comparable "
                 "across models"),
    headline_family=[(o, t) for o in ("treat", "lice") for t in CORE],
    multiplicity=("Holm step-down, family-wise error 0.05, across the 10 headline "
                  "hypotheses: the 5 CORE coefficients in M1 for each outcome. "
                  "Everything else is reported with unadjusted CIs and labelled "
                  "not confirmatory."),
    interpretation=("effect sizes and confidence intervals carry the "
                    "interpretation; this is an observational association study, "
                    "not a confirmatory trial"),
)

# Explicitly excluded from every v1.0 model, with the reason recorded in
# docs/REBUILD_DECISIONS.md.
EXCLUDED = {
    "production-area fixed effects (primary)": "absorb 86.8% of temperature; M2 only",
    "stratification alongside salinity": "Spearman -0.957; R2 swaps, never both",
    "share of sampled days below 25/30": "collinear with salinity (-0.937)",
    "present-day MTB and MTB-weighted neighbours": "2026 snapshot applied retrospectively",
    "cleaner-fish stocking": "management response / mediator",
    "operator identity": "2026 multi-valued snapshot, singleton-heavy",
    "traffic-light colour": "a function of the outcome",
    "hard_bottom_share": "tracks survey design (rho -0.235 with n reports)",
    "PreventLice copepodid density": "focal-farm emissions included: circular",
    "PreventLice profile depth": "hard-capped at 100 m; changes on 2024-01-01",
    "HI infection pressure": "10.4% coverage, endogenous to the panel",
    "NYTEK equipment state": "2024-2026 state selected by past burden",
    "realised production intensity": "partly downstream of burden",
    "sessile lice": "temperature-integrated, 9-19% counting efficiency",
}


def spec_dict() -> dict:
    return dict(version=SPEC_VERSION, frozen_on=FROZEN_ON, outcomes=OUTCOMES,
                terms=TERMS, plausibility=PLAUSIBILITY_RULES, core=CORE,
                depth=DEPTH, nytek=NYTEK, norkyst_unresolved=NORKYST_UNRESOLVED,
                samples=SAMPLES, models=MODELS, inference=INFERENCE,
                excluded=EXCLUDED)


SPEC_FINGERPRINT = hashlib.sha256(
    json.dumps(spec_dict(), sort_keys=True, default=str).encode("utf-8")
).hexdigest()[:16]


if __name__ == "__main__":
    print(f"RQ1 specification v{SPEC_VERSION} frozen {FROZEN_ON}")
    print(f"fingerprint {SPEC_FINGERPRINT}")
    print(f"{len(MODELS)} model definitions")
