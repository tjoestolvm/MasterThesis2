"""One simulated future of one production cycle, priced for every rule with the
unchanged kombo 4 engine (optimisation.policy_grid.context_from_inputs, biology,
ledger), and the same metrics for the observed cycle (the historical model, kombo 4)."""
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from aquaculture_model import ModelConfig, detect_cycles
from aquaculture_model.io import load_site_data
from economics.cashflows import CATEGORIES, evaluate, ledger
from optimisation.policy_grid import (build_context, context_from_inputs, lice_share, load_settings, plant, rules,
                                      simulate)
from scenarios.economic_input import economic_input
from .environment import Environment
from .treatments import TreatmentModel

# Per rule and future: these metrics (in this order) are stored.
METRICS = ["admissible", "pv_cost", "pv_kg", "cycle_weeks", "production_weeks", "harvest_weight_kg", "gutted_t",
           "feed_t", "mortality", "treatment_mortality", "treatment_weeks", "nominal_cost",
           *[f"pv_{c}" for c in CATEGORIES], *[f"cost_{c}" for c in CATEGORIES]]


def load_forward_settings(root):
    return json.loads((Path(root) / "config/forward.json").read_text(encoding="utf-8"))


def setup(root, fwd):
    """Static inputs: site, model config, observed cycle (its dates are the simulated
    period), environment, treatment model, forward rule grid."""
    root = Path(root)
    key = fwd["site"]
    entry = json.loads((root / "config/sites.json").read_text(encoding="utf-8"))[key]
    setup_json = json.loads((root / entry["setup"]).read_text(encoding="utf-8"))
    cfg = replace(ModelConfig(), locality_id=entry["locality_id"], **setup_json, harvest_policy="whole_cohort")
    export = load_site_data(root / entry["lusedata"], cfg.locality_id)
    profile = pd.read_csv(root / entry["preventlice"], parse_dates=["date"])
    cycles = detect_cycles(export)
    cycle = cycles.loc[cycles.cycle_id.eq(fwd["cycle"]) & cycles.complete_cycle].iloc[0]
    weeks = int(cycle.active_weeks_observed)
    dates = pd.date_range(cycle.cycle_start, periods=weeks, freq="7D")
    settings = dict(load_settings(root), harvest_weights_kg=fwd["harvest_weights_kg"],
                    transfer_weights_g=fwd["transfer_weights_g"])
    treatments = TreatmentModel(root, cfg.locality_id, export)
    return dict(root=root, key=key, entry=entry, cfg=cfg, export=export, cycle=cycle, dates=dates, weeks=weeks,
                settings=settings, env=Environment(profile), treatments=treatments, fwd=fwd)


def site_frame(dates, fields, lice, template):
    """Weekly site frame in the format of aquaculture_model.io.load_site_data."""
    keep = {"locality_id", "locality_name", "production_area", "production_area_code", "zone", "municipality",
            "county", "main_company"}
    f = template.iloc[[-1] * len(dates)].reset_index(drop=True)
    for c in f.columns:
        if c not in keep:
            kind = f[c].dtype.kind
            f[c] = np.nan if kind == "f" else 0 if kind in "iub" else pd.NaT if kind == "M" else ""
    f["date"] = pd.DatetimeIndex(dates)
    f["week_label"] = f.date.dt.strftime("%Y-%m-%d")
    iso = f.date.dt.isocalendar()
    f["year"], f["week"] = iso.year.astype(int).to_numpy(), iso.week.astype(int).to_numpy()
    f["temperature_observed"] = True
    f["is_fallow"] = False
    f["is_fallow_clean"] = False
    f["adult_female_lice"] = lice
    for c, v in fields.items():
        f[c] = v
    f["intervention_count"] = f.intervention_count.astype(int)
    return f


def rule_metrics(ctx, sid, transfer_g, harvest_kg):
    """Biology and ledger for one rule (as policy_grid.price, without the skeleton the
    kombo 4 report needs) and the metrics compared across models."""
    result, summary, strategy, cfg = simulate(ctx, sid, transfer_g, harvest_kg)
    inputs = pd.DataFrame([dict(scenario_id=sid, initial_fish=cfg.initial_fish, retained_lice_share=lice_share(ctx, sid))])
    rows = economic_input(result, inputs, [strategy], cfg, site_lice=ctx["lice"])
    book = ledger(rows, plant(strategy, cfg), ctx["params"], ctx["fallow_weeks"], ctx["protected_t"])
    ev = evaluate(book, ctx["params"])
    admissible = summary.policy_status == "harvested" and ev["status"] == "harvested"
    weekly = result.groupby("date").agg(base=("baseline_deaths", "sum"), treat=("treatment_deaths", "sum"),
                                        treated=("treatment_count", "max")).sort_index()
    n0 = cfg.initial_fish
    m = dict(admissible=float(admissible), pv_cost=ev["pv_cost_nok"], pv_kg=ev["pv_gutted_kg"],
             cycle_weeks=ev["cycle_weeks"], production_weeks=ev["production_weeks"],
             harvest_weight_kg=float(summary.harvest_mean_weight_kg) if admissible else np.nan,
             gutted_t=float(book.gutted_kg.sum()) / 1000, feed_t=float(result.feed_kg.sum()) / 1000,
             mortality=float((weekly.base.sum() + weekly.treat.sum()) / n0), treatment_mortality=float(weekly.treat.sum() / n0),
             treatment_weeks=float(weekly.treated.fillna(0).gt(0).sum()),
             nominal_cost=float(book[CATEGORIES].to_numpy().sum()),
             **{f"pv_{c}": float(ev[f"pv_{c}"]) for c in CATEGORIES},
             **{f"cost_{c}": float(book[c].sum()) for c in CATEGORIES})
    series = dict(mortality=((weekly.base + weekly.treat).cumsum() / n0).round(5).tolist(),
                  treated=weekly.treated.fillna(0).gt(0).astype(int).tolist())
    return [m[k] for k in METRICS], series


def price_all(ctx):
    """Metrics and weekly series (cumulative mortality, treatment weeks) of every rule."""
    out, series = {}, {}
    for sid, t, h in rules(ctx):
        k = f"{sid}|{t or 0}|{h:g}"
        out[k], series[k] = rule_metrics(ctx, sid, t, h)
    return out, series


def historical_context(st):
    """The observed cycle as in kombo 4 (observed treatments and temperatures, up to
    52 extension weeks without treatments), on the forward grid."""
    import optimisation.policy_grid as pg
    original = pg.load_settings
    pg.load_settings = lambda root: st["settings"]
    try:
        return build_context(st["root"], st["key"], st["fwd"]["cycle"])
    finally:
        pg.load_settings = original


def future(st, i):
    """Simulate future i and price every rule."""
    fwd = st["fwd"]
    rng = np.random.default_rng([fwd["seed"], i])
    env, tm, dates = st["env"], st["treatments"], st["dates"]
    lead = pd.date_range(dates[0] - pd.Timedelta(weeks=tm.lag), periods=tm.lag + len(dates), freq="7D")
    idx = env.draw(lead, rng)
    temp_all, cop_all = env.series(lead, idx, fwd.get("warming_c", 0.0))
    surface = env.surface_temperature(temp_all)
    temp, cop = temp_all[tm.lag:], cop_all[tm.lag:]
    base, effects, temp_lag = tm.base_eta(dates, surface)
    theta, cyc = tm.draw_multiplier(rng)
    treated = tm.simulate(base, effects, theta * cyc, rng)
    fields = tm.records_for(dates, treated, rng)
    profile = env.profile(dates, temp, cop)
    active = site_frame(dates, fields, np.full(len(dates), np.nan), st["export"])
    cycle = pd.Series(dict(cycle_start=dates[0], cycle_last_active_week=dates[-1]))
    lice = pd.Series(np.nan, index=pd.DatetimeIndex(dates))
    ctx = context_from_inputs(st["root"], st["settings"], st["key"], st["entry"], st["cfg"], active, profile, cycle, lice)
    metrics, series = price_all(ctx)
    band = (env.depths >= 1) & (env.depths <= 15)
    info = dict(theta=round(float(theta), 4), cycle_level=round(float(cyc), 4), treatment_weeks=int(treated.sum()),
                temperature=np.round(temp[:, band].mean(axis=1), 2).tolist(),
                treated=treated.astype(int).tolist(), methods=fields["intervention_methods"],
                block_weeks=[str(env.weeks[j].date()) for j in idx[tm.lag:]])
    return metrics, series, info


# Process-pool workers.
_W = {}


def init_worker(root):
    import warnings
    warnings.filterwarnings("ignore")
    fwd = load_forward_settings(root)
    _W.update(st=setup(root, fwd))


def task(i):
    return i, *future(_W["st"], i)


def history_task(rule):
    if "ctx" not in _W:
        _W["ctx"] = historical_context(_W["st"])
    sid, t, h = rule
    k = f"{sid}|{t or 0}|{h:g}"
    m, s = rule_metrics(_W["ctx"], sid, t, h)
    return k, m, s
