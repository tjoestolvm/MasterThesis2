"""The single biology → economics interface file: physical quantities only, no prices.

One row per scenario and simulated week. Economics reads this file (plus the run
manifest) and never imports the biological engine.
"""
import pandas as pd

COLUMNS = [
    "scenario_id", "technology", "stage", "week_index", "date", "state_date", "beyond_observed_fallow",
    "smolts_stocked", "fish_start", "weight_start_g", "weight_end_g", "biomass_start_kg",
    "feed_kg", "baseline_deaths", "treatment_deaths", "mortality_biomass_kg",
    "treatment_count", "treatment_methods", "treatment_categories", "treatment_coverage", "treated_cages", "treated_biomass_kg",
    "harvested_fish", "harvested_live_biomass_kg",
    "medicinal_treatment", "nonmedicinal_treatment", "adult_female_lice_proxy",
]
# Treatment categories from the biology's mortality classification (§ 12 of the
# production-area regulation distinguishes medicinal from physical treatments).
# Unresolved methods count as medicinal: the conservative reading.
MEDICINAL = {"medicinal", "hydrogen_peroxide", "unresolved"}
NONMEDICINAL = {"mechanical", "thermal", "freshwater"}


def _flag(categories, kinds):
    return categories.fillna("").map(lambda text: float(bool({c.strip() for c in text.split("|")} & kinds)))


def _lice_factor(technology, share):
    """Proxy scaling of observed adult female lice: open cages as observed,
    submerged by the kept treatment share s, closed units none (assumption)."""
    return {"conventional": 1.0, "submerged": share, "semi_closed": 0.0}[technology]


def _stage_cages(strategy, cfg):
    if strategy.technology == "staged":
        return {stage: c.cages for stage, c in strategy.stage_configs(cfg).items()}
    return {"full_cycle": strategy.model_config(cfg).cages}


def economic_input(weekly, summary, strategies, cfg, site_lice=None):
    """Extract the quantities that costs and revenues scale with.

    Treated cages and treated biomass = weekly site coverage (the max-overlap
    rule used by the biology) x the active stage's cage count or start-of-week
    biomass. A week with treatments counts as one treatment of those cages.
    Smolts are stocked once, in each scenario's first week. Stage is
    'full_cycle' for single-stage strategies. `site_lice` (observed adult female
    lice per fish, indexed by week date) gives the lice proxy for observed weeks;
    extension weeks have none.
    """
    technology = {s.scenario_id: s.technology for s in strategies}
    cages = {s.scenario_id: _stage_cages(s, cfg) for s in strategies}
    initial = summary.set_index("scenario_id")["initial_fish"]
    shares = summary.set_index("scenario_id").get("retained_lice_share")
    by_id = {s.scenario_id: s for s in strategies}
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
        categories = g.get("treatment_mortality_categories", pd.Series("", index=g.index))
        out["treatment_categories"] = categories.fillna("").to_numpy()
        out["medicinal_treatment"] = _flag(categories, MEDICINAL)
        out["nonmedicinal_treatment"] = _flag(categories, NONMEDICINAL)
        strategy = by_id[scenario_id]
        share = shares.get(scenario_id) if shares is not None else None
        share = 1.0 if share is None or pd.isna(share) else float(share)
        stage_tech = ({"nursery": strategy.nursery.technology, "growout": strategy.growout.technology}
                      if strategy.technology == "staged" else {})
        factor = stage.map(lambda st: _lice_factor(stage_tech.get(st, strategy.technology), share))
        observed = (pd.Series(g.date.map(site_lice).to_numpy(), index=g.index, dtype=float)
                    if site_lice is not None else pd.Series(float("nan"), index=g.index))
        observed[g.beyond_observed_fallow.astype(bool)] = float("nan")
        out["adult_female_lice_proxy"] = observed * factor
        frames.append(out[COLUMNS])
    return pd.concat(frames, ignore_index=True)
