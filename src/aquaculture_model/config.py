"""Shared biological parameters; strategies override the production unit (production_strategies.base)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelConfig:
    # Production setup: one cohort of 400,000 smolts in 2 cage positions of 200,000 fish
    # (akvakulturdriftsforskriften § 47a), split into 4 positions at 3 kg. Strategies override
    # the unit (semi-closed: one unit of 400,000 fish, no split).
    locality_id: int = 11611
    cages: int = 4
    stocked_cages: int = 2
    # Positions at the site (NYTEK, else estimated from MTB), the denominator for reported 'k cages'
    # treatment coverage; independent of the number of positions the cohort uses. Each run sets the
    # site's own count; None (unknown) counts such records as 'parts of the site'. The default 8 is
    # the NYTEK count of the default site (Naveide, 11611), used by the tests.
    site_cages: int | None = 8
    cage_volume_m3: float = 60_806.0
    max_fish_per_cage: int = 200_000
    max_density_kg_m3: float = 25.0
    # Site limit on standing biomass: the site's licensed capacity (MTB) from the aquaculture register,
    # set per cycle by run_all.cycle_config. The default is the capacity of the default site (Naveide,
    # 11611), used by the tests.
    site_mab_kg: float = 3_120_000.0

    # Splitting: the first week the mean weight is at least split_weight_g, moved to a crowding
    # treatment (thermal, mechanical, freshwater, or an average non-medicinal or national treatment)
    # within the next split_window_weeks weeks.
    # All fish fast split_fasting_days (median fasting before sorting and treatment,
    # Brønnbåtveilederen section 3.6); no added mortality (no source gives a number).
    split_weight_g: float = 3_000.0
    split_window_weeks: int = 2
    split_fasting_days: float = 4.0

    # Stocking / harvest
    # 200 g: Norwegian mean weight at release in the FHF/Nofima survey of large-smolt production
    # (Ytrestøyl et al., Nofima 15.06.2023: 200 g spring, 180 g autumn releases; no national register).
    initial_weight_g: float = 200.0
    initial_fish: int = 400_000
    # 5.0 kg live = 4.69 kg round weight; mean harvest weight 4.60-4.94 kg round in 2021-2025
    # (Fiskeridirektoratet biomass statistics, harvested kg / harvested fish, own calculation).
    harvest_weight_g: float = 5_000.0

    # Fasting before the whole-cohort harvest in degree-days: most slaughterhouses want at least
    # 50 degree-days (Sjømat Norge 2020, Tiltaksveileder, section 6.5); days = 50 / weekly
    # temperature, at most harvest_fasting_max_days.
    harvest_fasting_degree_days: float | None = 50.0
    harvest_fasting_max_days: float = 7.0
    # Fixed fasting days, used only when harvest_fasting_degree_days is None: the nursery transfer
    # (staged.py sets it to the strategy's transfer_fasting_days).
    harvest_fasting_days: float = 3.0

    # Growth: Skretting's SGR model (% per day; code received from Skretting, December 2026), read
    # as a daily compound rate, W(d+1) = W(d) (1 + SGR/100) (Skretting's definition, M. Kashafutdinov 2026-12-11). Used between the temperature limits (the 2012 table's range;
    # the polynomial turns negative below about 1 C and at 22 C); outside them the nearest limit is
    # used and the week is flagged (modelling assumption).
    growth_formula_path: str = "data/growth/skretting_sgr_formula.json"
    growth_temperature_min_c: float = 1.0
    growth_temperature_max_c: float = 20.0
    # Baseline TGC against which Walde et al. (2023, Table 2) measure the growth change after
    # treatment; the share of a week's growth lost is -delta / tgc_base (thermal 0.956 / 2.8 = 34%).
    tgc_base: float = 2.8

    # Feed: provisional shared feed-per-biomass-gain assumption.
    # Source-table FFbio columns are preserved for provenance, not applied.
    fcr: float = 1.25

    # Background mortality: mean mortality in months without non-medicinal lice treatments,
    # 4.48 dead per 1,000 fish per month (Oliveira et al. 2021, Table 1; months above 2% excluded),
    # compounded over the 78-week reference period (546 days = 17.9 months): 7.7%. Constant weekly
    # risk, as the baseline in Walde et al. (2023); real mortality is higher after sea transfer and
    # towards harvest (Bang Jensen et al. 2020; Oliveira et al. 2021).
    baseline_cycle_mortality: float = 1 - (1 - 0.00448) ** (78 * 7 / (365.25 / 12))
    mortality_reference_weeks: int = 78

    # Days without feed before a treatment: Walde et al. (2023, Table 2), 5 days for every
    # method (mean 5.6 in their data). In-feed treatments: none.
    fasting_days_thermal: float = 5.0
    fasting_days_mechanical: float = 5.0
    fasting_days_freshwater: float = 5.0
    fasting_days_bath: float = 5.0
    fasting_days_feed: float = 0.0

    # Change in TGC in the seven days after treatment, measured against the growth rate before
    # fasting: Walde et al. (2023, Table 2). Baths take the value of their product; a bath whose
    # product cannot be identified takes the smaller (medicinal) value. In-feed: none.
    delta_tgc_thermal: float = -0.95581
    delta_tgc_mechanical: float = -0.92332
    delta_tgc_freshwater: float = -0.88385
    delta_tgc_hydrogen_peroxide: float = -0.56656
    delta_tgc_medicinal: float = -0.36908
    delta_tgc_bath: float = -0.36908
    delta_tgc_feed: float = 0.0

    # Treated share when only "parts of the site" were treated and no cage count is given
    # (before 2024): mean share of positions treated in such records in 2024-25.
    partial_site_coverage: float = 0.30437

    # Lice-free period after the transfer from the semi-closed nursery (staged strategies): the
    # transferred fish carry no lice, and a treatment needs adult female lice. Female salmon lice
    # pass lice_stages_to_adult stages from copepodid to adult at the mean daily molt rate
    # r(T) = b T^2 + c T + d stages per day (Hamre et al. 2019, Aquacult Environ Interact 11:429-443,
    # Table 3, females, fitted 6-21 C; one generation 5 / r(T) days: 68 at 6 C, 36 at 10 C, 21 at 15 C;
    # Stien et al. 2005 agree within days). The grow-out accumulates r(T) x 7 / 5 generations per week
    # at its own depth temperature; treatment records in weeks that end before
    # transfer_lice_free_generations generations have passed are removed.
    lice_molt_rate_b: float = 0.000485
    lice_molt_rate_c: float = 0.008667
    lice_molt_rate_d: float = 0.003750
    lice_stages_to_adult: int = 5
    transfer_lice_free_generations: float = 1.0

    # Walde et al. (2023), Table 2, doi:10.1016/j.prevetmed.2023.106062.
    # Listed daily excess rates used as fixed scenario coefficients, not claimed
    # to be observed means/medians. The seven-day loss is applied once, in the treatment week; with
    # several records in a week, the largest loss.
    treatment_mortality_days: float = 7.0
    mortality_daily_thermal: float = 0.000766
    mortality_daily_mechanical: float = 0.000646
    mortality_daily_hydrogen_peroxide: float = 0.000727
    mortality_daily_freshwater: float = 0.0000905
    mortality_daily_medicinal: float = 0.0000105
    mortality_daily_feed: float = 0.0

    # Average treatments from the 2024-25 records (build_site_inputs.treatment_averages, written to
    # data/sites/treatment_averages.json; a test keeps these equal). Effects are record-weighted
    # means of the method effects above.
    # Non-medicinal treatment of unknown method ('ikke-medikamentell' before 2024, 'annen
    # behandling'): mechanical 44%, thermal 41%, freshwater 15% of known non-medicinal records.
    fasting_days_nonmedicinal_average: float = 5.0
    delta_tgc_nonmedicinal_average: float = -0.93061
    mortality_daily_nonmedicinal_average: float = 0.00061042
    nonmedicinal_average_freshwater_share: float = 0.15213
    # Average reported treatment of any kind, weighted by coverage, for the break-even schedules;
    # records classified as in the engine (unresolved baths: bath fasting and growth loss, no mortality).
    fasting_days_national_average: float = 4.28298
    delta_tgc_national_average: float = -0.76886
    mortality_daily_national_average: float = 0.00049794
    national_average_coverage: float = 0.46714
    national_average_freshwater_share: float = 0.11828

