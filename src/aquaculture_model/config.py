from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class ModelConfig:
    # Legacy smooth-U mortality shape and numerical calibration settings.
    mortality_shape_floor: float = 0.65
    mortality_early_amplitude: float = 1.35
    mortality_early_decay_weeks: float = 5.0
    mortality_late_amplitude: float = 0.85
    mortality_late_midpoint_weeks: float = 60.0
    mortality_late_scale_weeks: float = 7.0
    mortality_scale_upper_bound: float = 0.2
    mortality_probability_ceiling: float = 0.99
    mortality_calibration_iterations: int = 80
    constraint_tolerance: float = 1e-9

    # Site / production setup
    locality_id: int = 11611
    cages: int = 8
    # Cages at the site, the denominator for reported 'k cages' treatment coverage; independent of the
    # number of units modelled (one unit of 200,000 fish per strategy, akvakulturdriftsforskriften § 47a).
    site_cages: int = 8
    cage_volume_m3: float = 60_806.0
    max_fish_per_cage: int = 200_000
    max_density_kg_m3: float = 25.0
    site_mab_kg: float = 3_120_000.0

    # Stocking / harvest
    initial_weight_g: float = 150.0
    initial_fish: int = 690_000
    harvest_weight_g: float = 5_000.0
    # Shared operational policy only; diagnostic biology ignores these settings.
    harvest_policy: str = "final_only"  # comparisons use "whole_cohort"; legacy: "capacity_partial", "cage_by_cage"
    minimum_partial_harvest_weight_g: float = 4_500.0
    operational_harvest_weight_g: float = 5_500.0

    # Fasting shared across technologies; slots/upper window apply only to legacy cage harvesting.
    harvest_cages_per_week: int = 1
    harvest_fasting_days: float = 3.0  # used only when harvest_fasting_degree_days is None
    # Fasting before harvest in degree-days: most slaughterhouses want at least 50 degree-days
    # (Sjømat Norge 2020, Tiltaksveileder, section 6.5); days = 50 / weekly temperature, at most 7.
    harvest_fasting_degree_days: float | None = 50.0
    # None means unverified/unconstrained transport, not infinite real capacity.
    harvest_max_batch_biomass_kg: float | None = None

    # Growth
    growth_engine: str = "skretting_table"  # sole supported engine, Skretting 2012
    growth_table_path: str = "data/growth/skretting_2012_sgr.csv"
    growth_table_boundary_policy: str = "clamp"  # "clamp" is an explicit scenario assumption
    # Baseline TGC against which Walde et al. (2023, Table 2) measure the growth change after
    # treatment; the share of a week's growth lost is -delta / tgc_base (thermal 0.956 / 2.8 = 34%).
    tgc_base: float = 2.8
    temperature_cap_c: float = 14.0

    # Feed: provisional shared feed-per-biomass-gain assumption.
    # Source-table FFbio columns are preserved for provenance, not applied.
    fcr: float = 1.25

    # Background mortality: mean mortality in months without non-medicinal lice treatments,
    # 4.48 dead per 1,000 fish per month (Oliveira et al. 2021, Table 1; months above 2% excluded),
    # compounded over the 78-week reference period (546 days = 17.9 months): 7.7%.
    baseline_monthly_mortality: float = 0.00448
    baseline_cycle_mortality: float = 1 - (1 - 0.00448) ** (78 * 7 / (365.25 / 12))
    mortality_reference_weeks: int = 78
    # Constant weekly risk, as the baseline in Walde et al. (2023); real mortality is higher after sea
    # transfer and towards harvest (Bang Jensen et al. 2020; Oliveira et al. 2021). "smooth_u" kept as option.
    mortality_profile: str = "constant"  # "constant" or "smooth_u"

    # Days without feed before a treatment: Walde et al. (2023, Table 2), 5 days for every
    # method (mean 5.6 in their data).
    fasting_days_thermal: float = 5.0
    fasting_days_mechanical: float = 5.0
    fasting_days_freshwater: float = 5.0
    fasting_days_bath: float = 5.0

    # Change in TGC in the seven days after treatment, measured against the growth rate before
    # fasting: Walde et al. (2023, Table 2). Baths take the value of their product; a bath whose
    # product cannot be identified takes the smaller (medicinal) value.
    delta_tgc_thermal: float = -0.95581
    delta_tgc_mechanical: float = -0.92332
    delta_tgc_freshwater: float = -0.88385
    delta_tgc_hydrogen_peroxide: float = -0.56656
    delta_tgc_medicinal: float = -0.36908
    delta_tgc_bath: float = -0.36908

    # Unknown "parts of site" treatment coverage.
    partial_site_coverage: float = 0.50

    # When several treatment records occur in one week and cage overlap is
    # unknown, use the largest covered fraction and the strongest penalty.
    overlap_policy: str = "max"

    # Walde et al. (2023), Table 2, doi:10.1016/j.prevetmed.2023.106062.
    # Listed daily excess rates used as fixed scenario coefficients, not claimed
    # to be observed means/medians. Seven-day losses are applied once per event.
    treatment_mortality_mode: str = "method_specific"  # or "legacy"
    treatment_mortality_days: float = 7.0
    mortality_daily_thermal: float = 0.000766
    mortality_daily_mechanical: float = 0.000646
    mortality_daily_hydrogen_peroxide: float = 0.000727
    mortality_daily_freshwater: float = 0.0000905
    mortality_daily_medicinal: float = 0.0000105
    # Legacy scalar probability is used ONLY in legacy mode (zero disables this mortality component).
    treatment_mortality_rate: float = 0.0


METHOD_RULES = {
    "termisk": ("thermal", "fasting_days_thermal", "delta_tgc_thermal"),
    "mekanisk": ("mechanical", "fasting_days_mechanical", "delta_tgc_mechanical"),
    "ferskvann": ("freshwater", "fasting_days_freshwater", "delta_tgc_freshwater"),
    "badebehandling": ("bath", "fasting_days_bath", "delta_tgc_bath"),
}
