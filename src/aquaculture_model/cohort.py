"""One cohort through the weeks: growth, losses, splitting, capacity checks and harvest.

All fish of the cohort have the same weight and are spread evenly over the cages in use, so the
cohort is described by its fish count, mean weight and number of cages. It is stocked in
`stocked_cages` cages and, when that is fewer than `cages`, split into all cages once the mean
weight reaches the split weight. The whole cohort is harvested in the first week whose
fasting-adjusted end weight reaches the target.
"""
import pandas as pd
from .growth import potential_gain, growth_retention
from .treatments import weekly_treatments

# Treatments that crowd the fish, so a split can be done in the same operation.
CROWDING = {"thermal", "mechanical", "freshwater", "nonmedicinal_average", "national_average"}


def harvest_fasting(cfg, temperature_c):
    """Days without feed before harvest: degree-days / temperature, at most 7 (fixed days if no degree-days)."""
    if cfg.harvest_fasting_degree_days is None:
        return cfg.harvest_fasting_days
    return min(7.0, cfg.harvest_fasting_degree_days / max(float(temperature_c), 1e-9))


def split_week(weeks, t, cfg):
    """Week of the split when the cohort first reaches the split weight in week t.

    The first week in t .. t + split_window_weeks with a crowding treatment, otherwise week t.
    """
    for k in range(t, min(t + cfg.split_window_weeks + 1, len(weeks))):
        if CROWDING & set(weeks.treatment_methods.iloc[k].split(" | ")):
            return k
    return t


def check_stocking(cfg):
    """The stocked cages must hold the smolts within the fish, density and site limits."""
    biomass = cfg.initial_fish * cfg.initial_weight_g / 1000
    if not 1 <= cfg.stocked_cages <= cfg.cages:
        raise ValueError("Stocked cages must be between one and the number of cages")
    if cfg.initial_fish / cfg.stocked_cages > cfg.max_fish_per_cage:
        raise ValueError("Initial fish per cage exceeds the limit")
    if biomass / cfg.stocked_cages / cfg.cage_volume_m3 > cfg.max_density_kg_m3 or biomass > cfg.site_mab_kg:
        raise ValueError("Initial biomass exceeds the density or site limit")


def run_cohort(data, cfg):
    """Weekly results from stocking to harvest, a capacity breach or the end of `data`; and the status."""
    check_stocking(cfg)
    weeks = weekly_treatments(data, cfg)
    fish, weight, cages = float(cfg.initial_fish), float(cfg.initial_weight_g), cfg.stocked_cages
    split_at = None if cfg.stocked_cages < cfg.cages else -1  # -1: no split
    tolerance = 1e-9
    rows, status = [], "target_not_reached_within_input"
    for t, week in enumerate(weeks.itertuples(index=False)):
        if split_at is None and weight >= cfg.split_weight_g:
            split_at = split_week(weeks, t, cfg)
        operation = cfg.split_fasting_days if t == split_at else 0.0
        potential, flags = potential_gain(weight, week.temperature_c, cfg)
        effects = (cfg, week.post_coverage, week.post_delta_tgc, week.treatment_coverage, week.fasting_days)
        # Harvest this week if the cohort reaches the target even with harvest fasting.
        fasted = weight + potential * growth_retention(*effects, max(operation, harvest_fasting(cfg, week.temperature_c)))
        harvest = fasted >= cfg.harvest_weight_g
        end_weight = fasted if harvest else weight + potential * growth_retention(*effects, operation)
        baseline = fish * week.baseline_mortality_rate
        treatment = (fish - baseline) * week.treatment_mortality_rate
        survivors = fish - baseline - treatment
        # Capacity at the week's peak (start fish at end weight), before deaths.
        peak_kg = fish * end_weight / 1000
        checks = dict(fish_count_ok=fish / cages <= cfg.max_fish_per_cage + tolerance,
                      density_ok=peak_kg / cages / cfg.cage_volume_m3 <= cfg.max_density_kg_m3 + tolerance,
                      mab_ok=peak_kg <= cfg.site_mab_kg + tolerance)
        feasible = all(checks.values())
        harvested = survivors if harvest and feasible else 0.0
        end_fish = survivors - harvested
        moved = 0.0
        if t == split_at and end_fish > 0:
            moved = end_fish * (cfg.cages - cages) / cfg.cages  # the fish for the new cages
            cages = cfg.cages
        growth_kg = fish * (end_weight - weight) / 1000
        rows.append(dict(week._asdict(), weight_start_g=weight, weight_end_g=end_weight,
                         fish_start=fish, fish_end=end_fish, biomass_start_kg=fish * weight / 1000,
                         biomass_end_kg=end_fish * end_weight / 1000, peak_biomass_kg=peak_kg,
                         biomass_growth_kg=growth_kg, feed_kg=cfg.fcr * growth_kg,
                         baseline_deaths=baseline, treatment_deaths=treatment,
                         mortality_biomass_kg=(baseline + treatment) * end_weight / 1000,
                         harvested_fish=harvested, harvested_biomass_kg=harvested * end_weight / 1000,
                         operation_fasting_days=operation, split=t == split_at,
                         moved_fish=moved, moved_biomass_kg=moved * end_weight / 1000,
                         occupied_cages=cages if end_fish > 0 else 0,
                         density_kg_m3=end_fish / cages * end_weight / 1000 / cfg.cage_volume_m3,
                         **checks, **flags))
        fish, weight = end_fish, end_weight
        if not feasible or harvested:
            status = "harvested" if harvested else "capacity_infeasible"
            break
    return pd.DataFrame(rows), status


def summarise(weekly, initial_fish, status):
    """One-row summary of a cohort's weekly results."""
    last = weekly.iloc[-1]
    harvested_fish, harvested_kg = weekly.harvested_fish.sum(), weekly.harvested_biomass_kg.sum()
    deaths = weekly.baseline_deaths.sum() + weekly.treatment_deaths.sum()
    split = weekly.loc[weekly.split]
    return pd.DataFrame([dict(
        policy_status=status, observed_start_date=weekly.date.iloc[0], end_date=last.state_date,
        simulated_weeks=len(weekly), harvest_date=last.state_date if status == "harvested" else pd.NaT,
        harvested_fish=harvested_fish, harvested_biomass_kg=harvested_kg,
        harvest_mean_weight_kg=harvested_kg / harvested_fish if harvested_fish else float("nan"),
        remaining_fish=last.fish_end, remaining_biomass_kg=last.biomass_end_kg,
        split_date=split.state_date.iloc[0] if len(split) else pd.NaT,
        split_weight_kg=split.weight_end_g.iloc[0] / 1000 if len(split) else float("nan"),
        split_with_treatment=bool(len(split) and split.treatment_count.iloc[0] > 0),
        cumulative_baseline_deaths=weekly.baseline_deaths.sum(),
        cumulative_treatment_deaths=weekly.treatment_deaths.sum(), cumulative_feed_kg=weekly.feed_kg.sum(),
        accounting_residual_fish=initial_fish - last.fish_end - deaths - harvested_fish)])
