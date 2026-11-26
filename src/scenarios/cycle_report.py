"""Per-cycle comparison table from the biological outputs."""
import pandas as pd


def comparison_table(weekly, summary):
    """One row per strategy: timing, harvest, losses, feed, treatments and capacity checks.

    Harvest is never counted as mortality. treatment_weeks_removed counts every reported treatment week
    that a strategy's rules removed; for staged strategies it includes the nursery weeks, the weeks removed
    by the submerged rule and the lice-free weeks after transfer (treatment_weeks_quarantined, a part of it).
    """
    rows = []
    for s in summary.itertuples(index=False):
        g = weekly.loc[weekly.scenario_id.eq(s.scenario_id)]
        start = pd.Timestamp(s.observed_start_date)
        harvested = s.policy_status == "harvested"
        rows.append(dict(cycle_id=s.cycle_id, scenario_id=s.scenario_id, policy_status=s.policy_status,
            harvest_date=s.harvest_date,
            days_to_harvest=(pd.Timestamp(s.harvest_date) - start).days if harvested else float("nan"),
            harvested_fish=s.harvested_fish, harvested_live_biomass_t=s.harvested_biomass_kg/1000,
            mean_harvest_weight_kg=s.harvest_mean_weight_kg,
            background_deaths_percent=100*s.cumulative_baseline_deaths/s.initial_fish,
            treatment_deaths_percent=100*s.cumulative_treatment_deaths/s.initial_fish,
            harvested_percent=100*s.harvested_fish/s.initial_fish,
            weeks_after_observed_fallowing=s.weeks_beyond_observed_fallow,
            cumulative_feed_t=s.cumulative_feed_kg/1000,
            treatment_weeks=int(g.treatment_count.gt(0).sum()),
            treatment_weeks_removed=s.treatment_weeks_removed,
            treatment_weeks_quarantined=getattr(s, "treatment_weeks_quarantined", 0),
            lice_exposure_ratio=s.lice_exposure_ratio, retained_lice_share=s.retained_lice_share,
            treatment_weighted_exposure=g.treatment_coverage.sum(),
            split_date=s.split_date, split_weight_kg=s.split_weight_kg, split_with_treatment=s.split_with_treatment,
            transfer_date=getattr(s, "transfer_date", pd.NaT),
            transfer_weight_kg=getattr(s, "transfer_weight_kg", float("nan")),
            peak_standing_biomass_t=g.peak_biomass_kg.max()/1000,
            capacity_status="pass" if g[["mab_ok", "density_ok", "fish_count_ok"]].all().all() else "failed"))
    result = pd.DataFrame(rows)
    result["treatment_weeks_quarantined"] = result.treatment_weeks_quarantined.fillna(0).astype(int)
    by = weekly.groupby("scenario_id")
    result["temperature_boundary_weeks"] = result.scenario_id.map(by.growth_temperature_outside_table.sum())
    result["weight_boundary_weeks"] = result.scenario_id.map(by.growth_weight_outside_table.sum())
    return result
