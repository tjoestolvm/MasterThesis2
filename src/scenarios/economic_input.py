"""The single biology → economics interface file: physical quantities only, no prices.

One row per scenario and simulated week. Economics reads this file (plus the run
manifest) and never imports the biological engine.
"""
import pandas as pd

COLUMNS = [
    "scenario_id", "technology", "stage", "week_index", "date", "state_date", "beyond_observed_fallow",
    "smolts_stocked", "fish_start", "weight_start_g", "weight_end_g", "biomass_start_kg",
    "feed_kg", "baseline_deaths", "treatment_deaths", "mortality_biomass_kg",
    "treatment_count", "treatment_methods", "treatment_coverage", "treated_cages", "treated_biomass_kg",
    "harvested_fish", "harvested_live_biomass_kg",
]


def _stage_cages(strategy, cfg):
    if strategy.technology == "staged":
        return {stage: c.cages for stage, c in strategy.stage_configs(cfg).items()}
    return {"full_cycle": strategy.model_config(cfg).cages}


def economic_input(weekly, summary, strategies, cfg):
    """Extract the quantities that costs and revenues scale with.

    Treated cages and treated biomass = weekly site coverage (the max-overlap
    rule used by the biology) x the active stage's cage count or start-of-week
    biomass. A week with treatments counts as one treatment of those cages.
    Smolts are stocked once, in each scenario's first week. Stage is
    'full_cycle' for single-stage strategies.
    """
    technology = {s.scenario_id: s.technology for s in strategies}
    cages = {s.scenario_id: _stage_cages(s, cfg) for s in strategies}
    initial = summary.set_index("scenario_id")["initial_fish"]
    frames = []
    for scenario_id, g in weekly.groupby("scenario_id", sort=False):
        g = g.sort_values("date").reset_index(drop=True)
        stage = g["stage"].fillna("full_cycle") if "stage" in g else pd.Series("full_cycle", index=g.index)
        out = pd.DataFrame({
            "scenario_id": scenario_id,
            "technology": technology[scenario_id],
            "stage": stage,
            "week_index": range(len(g)),
            "date": g.date, "state_date": g.state_date,
            "beyond_observed_fallow": g.beyond_observed_fallow,
            "smolts_stocked": 0.0,
            "fish_start": g.fish_start, "weight_start_g": g.weight_start_g, "weight_end_g": g.weight_end_g,
            "biomass_start_kg": g.biomass_start_kg, "feed_kg": g.feed_kg,
            "baseline_deaths": g.baseline_deaths, "treatment_deaths": g.treatment_deaths,
            "mortality_biomass_kg": g.mortality_biomass_kg,
            "treatment_count": g.treatment_count, "treatment_methods": g.treatment_methods.fillna(""),
            "treatment_coverage": g.treatment_coverage,
            "treated_cages": g.treatment_coverage * stage.map(cages[scenario_id]),
            "treated_biomass_kg": g.treatment_coverage * g.biomass_start_kg,
            "harvested_fish": g.harvested_fish, "harvested_live_biomass_kg": g.harvested_biomass_kg,
        })
        out.loc[0, "smolts_stocked"] = float(initial[scenario_id])
        frames.append(out[COLUMNS])
    return pd.concat(frames, ignore_index=True)
