"""Data behind the context and validation figures: variation within and between production areas,
temperature by depth over the year, the season of reported treatments, and modelled against observed
cycle length. Reads only existing inputs and model output; no model runs.
"""
import numpy as np
import pandas as pd
from production_strategies.staged import louse_generations
from .style import ALTERNATIVES

REGIONS = {"South (PO1–2)": [1, 2], "West (PO3–4)": [3, 4], "Møre and Mid-Norway (PO5–7)": [5, 6, 7],
           "Helgeland to Lofoten (PO8–9)": [8, 9], "North (PO10–13)": [10, 11, 12, 13]}
REGION_OF = {po: name for name, areas in REGIONS.items() for po in areas}
DEPTH_BANDS = {"conventional": "1–15 m (open net)", "submerged": "15–30 m (submerged)", "semi_closed": "35 m (semi-closed intake)"}


def area_variance(site, strategies=ALTERNATIVES):
    """Share of the variance of the site cost gap that lies between production areas (eta squared) and within them."""
    rows = []
    for sid in strategies:
        g = site[["production_area", f"gap_{sid}"]].dropna()
        x = g[f"gap_{sid}"]
        total = ((x - x.mean()) ** 2).sum()
        between = (g.groupby("production_area")[f"gap_{sid}"].agg(["mean", "size"])
                   .pipe(lambda a: (a["size"] * (a["mean"] - x.mean()) ** 2).sum()))
        rows.append(dict(scenario_id=sid, sites=len(g), between_share=between / total, within_share=1 - between / total,
                         within_sd=np.sqrt((total - between) / len(g)),
                         between_sd=np.sqrt(between / len(g))))
    return pd.DataFrame(rows)


def temperature_by_week(runs, cycles):
    """Mean temperature by region, depth band and week of the year over the weeks with fish of the compared
    cycles (the model's weekly temperature for conventional, submerged and semi-closed production)."""
    frames = []
    for key, po in cycles.production_area.items():
        w = pd.read_csv(runs / "cycles" / key / "weekly_results.csv", usecols=["scenario_id", "date", "temperature_c"],
                        parse_dates=["date"])
        w = w[w.scenario_id.isin(DEPTH_BANDS)]
        frames.append(w.assign(region=REGION_OF[int(po)]))
    d = pd.concat(frames, ignore_index=True)
    d["week"] = d.date.dt.isocalendar().week.clip(upper=52).astype(int)
    return (d.groupby(["region", "scenario_id", "week"]).temperature_c.agg(["mean", "count"]).reset_index()
            .rename(columns={"mean": "temperature_c", "count": "site_weeks"}))


def _active_site_weeks(site_weeks_path, site, years):
    """Site-weeks with fish at the compared sites in `years`, with their number of reported treatments."""
    w = pd.read_csv(site_weeks_path, sep=";", usecols=["locality_id", "year", "week", "is_fallow", "intervention_count"])
    return w[w.locality_id.isin(site.index) & w.year.isin(years) & ~w.is_fallow.astype(str).str.lower().eq("true")]


def treatment_season(site_weeks_path, site, years=range(2020, 2026)):
    """Share of active site-weeks with at least one reported treatment, by region and week of the year, at the
    compared sites (BarentsWatch records as used by the model; all reported methods, including in-feed)."""
    w = _active_site_weeks(site_weeks_path, site, years)
    w = w.assign(region=w.locality_id.map(site.production_area).map(REGION_OF), week=w.week.clip(upper=52),
                 treated=w.intervention_count.fillna(0).gt(0))
    return (w.groupby(["region", "week"]).agg(share_treated=("treated", "mean"), site_weeks=("treated", "size"))
            .reset_index())


def generations_to_first_treatment(runs, cycles, cfg):
    """Per cycle: louse generations from stocking to the first week with a reported treatment.

    Uses the conventional strategy's weekly results (results/simulation/runs/cycles/<key>/
    weekly_results.csv), i.e. the replayed (observed) treatment records at the conventional 1-15 m
    temperature. The first treatment week is the first week with at least one reported record of any
    method (treatment_count > 0). Generations are summed over the weeks from the stocking week up to,
    not including, that week, at louse_generations per week (Hamre et al. 2019 female molt rate, as for
    the lice-free period after transfer in staged.py). A cycle without a reported treatment has NaN.
    """
    rows = []
    for key in cycles.index:
        w = pd.read_csv(runs / "cycles" / key / "weekly_results.csv",
                        usecols=["scenario_id", "date", "temperature_c", "treatment_count"])
        w = w[w.scenario_id.eq("conventional")].sort_values("date").reset_index(drop=True)
        treated = np.flatnonzero(w.treatment_count.fillna(0).to_numpy() > 0)
        per_week = louse_generations(w.temperature_c, cfg)
        first = int(treated[0]) if len(treated) else None
        rows.append(dict(key=key, weeks_to_first_treatment=first if first is not None else np.nan,
                         generations_to_first_treatment=float(per_week[:first].sum()) if first is not None else np.nan))
    return pd.DataFrame(rows)


def cycle_validation(summary_all, cycles, used_keys, strategy="conventional"):
    """Per cycle: observed weeks from stocking to fallowing against modelled weeks from stocking to harvest under
    `strategy` (conventional by default), and whether the cycle is used in the results (plausibility criterion on
    conventional production and every strategy harvested)."""
    conv = summary_all[summary_all.scenario_id.eq(strategy) & summary_all.policy_status.eq("harvested")]
    c = cycles.set_index("key")
    out = pd.DataFrame({"key": conv.key.to_numpy(), "production_area": conv.production_area_code.to_numpy(),
                        "modelled_weeks": conv.days_to_harvest.to_numpy() / 7,
                        "weeks_after_observed_fallowing": conv.weeks_after_observed_fallowing.to_numpy()})
    stocked, fallow = c.stocked.reindex(out.key), c.observed_fallow_start.reindex(out.key)
    out["observed_weeks"] = ((fallow - stocked).dt.days / 7).to_numpy()
    out["region"] = out.production_area.astype(int).map(REGION_OF)
    out["used"] = out.key.isin(used_keys)
    return out.assign(scenario_id=strategy)


def treatment_season_by_area(site_weeks_path, site, years=range(2020, 2026)):
    """As treatment_season, by production area: share of active site-weeks with a treatment per week of the year."""
    w = _active_site_weeks(site_weeks_path, site, years)
    w = w.assign(production_area=w.locality_id.map(site.production_area).astype(int), week=w.week.clip(upper=52),
                 treated=w.intervention_count.fillna(0).gt(0))
    out = (w.groupby(["production_area", "week"]).agg(share_treated=("treated", "mean"), site_weeks=("treated", "size"))
           .reset_index())
    sites = w.groupby("production_area").locality_id.nunique()
    return out.assign(sites=out.production_area.map(sites))
