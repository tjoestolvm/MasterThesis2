"""Run every strategy at a case site with a borrowed lice situation.

The case site's own inputs (PreventLice temperatures by depth, the weekly calendar from
stocking, capacity and setup) are kept. Only the weekly treatment reports are replaced by
those of a borrowed cycle, week by week from stocking; past the borrowed cycle's last week
its seasonal pattern repeats from 52 weeks earlier. Each strategy then applies its own rule
to the borrowed reports (open: all; submerged: keeps the share R^0.5 of the lice episodes;
semi-closed: none; staged: none in phase 1), so fasting, growth loss, treatment mortality
and treatment cost follow from the unchanged engine. Assumption variants (the exponent, a
fixed share kept in the semi-closed unit, its mortality) change the strategy settings only.
"""
import json
from dataclasses import replace
from pathlib import Path

import pandas as pd

from aquaculture_model import ModelConfig, detect_cycles
from aquaculture_model.io import load_site_data
from economics import skeleton
from economics.parameters import load_parameters, value
from optimisation import policy_grid as pg
from production_strategies import conventional, semi_closed, staged, submerged
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import extension_weeks

from .library import FIELDS


SETTINGS = "config/partial_budget_model.json"


def model_changes(model):
    """ModelConfig changes from the "model" block of the settings. The monthly background
    mortality is compounded over the reference period, as in aquaculture_model.config."""
    changes = {k: v for k, v in model.items() if not k.startswith("_")}
    if "baseline_monthly_mortality" in changes:
        m, weeks = changes["baseline_monthly_mortality"], ModelConfig().mortality_reference_weeks
        changes["baseline_cycle_mortality"] = 1 - (1 - m) ** (weeks * 7 / (365.25 / 12))
    return changes


def case_inputs(root, site_key, cycle_id):
    """Everything about the case site and cycle that does not depend on the lice situation."""
    root = Path(root)
    settings = pg.load_settings(root)
    model = json.loads((root / SETTINGS).read_text(encoding="utf-8")).get("model", {})
    entry = json.loads((root / "config/sites.json").read_text(encoding="utf-8"))[site_key]
    setup = json.loads((root / entry["setup"]).read_text(encoding="utf-8"))
    cfg = replace(ModelConfig(), locality_id=entry["locality_id"], **setup, harvest_policy="whole_cohort",
                  **model_changes(model))
    site = load_site_data(root / entry["lusedata"], cfg.locality_id)
    profile = pd.read_csv(root / entry["preventlice"], parse_dates=["date"])
    cycles = detect_cycles(site)
    cycle = cycles.loc[cycles.cycle_id.eq(cycle_id) & cycles.complete_cycle].iloc[0]
    active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
    active = pd.concat([active, extension_weeks(site, profile, cycle, settings["max_extension_weeks"])],
                       ignore_index=True)
    active["beyond_observed_fallow"] = active.date.gt(cycle.cycle_last_active_week)
    params = load_parameters(*(root / p for p in pg.PARAMETER_FILES))
    return dict(root=root, settings=settings, site_key=site_key, entry=entry, cfg=cfg, cycle=cycle,
                site=site, profile=profile, active=active.reset_index(drop=True), params=params,
                production_area=int(pd.to_numeric(site.production_area_code, errors="coerce").dropna().iloc[0]))


def borrowed(active, frame):
    """Copy of the case's weekly input with the treatment reports of a borrowed cycle."""
    out = active.copy()
    n = len(frame)
    for i in range(len(out)):
        j = i
        while j >= n:
            j -= 52
        row = frame.iloc[j]
        for f in FIELDS:
            out.at[i, f] = row[f]
    out["intervention_count"] = pd.to_numeric(out.intervention_count, errors="coerce").fillna(0)
    return out


def context(inp, active, overrides=None, only=None):
    """A policy_grid context for the given weekly input (as policy_grid.build_context).

    overrides: {scenario id: {StrategyConfig field: value}}, applied to the base strategies
    before the staged ones are built from them, so a staged strategy inherits the change
    of its nursery or grow-out stage. only: strategy ids to prepare (all when None)."""
    root, settings, cfg, profile = inp["root"], inp["settings"], inp["cfg"], inp["profile"]
    base = {s.scenario_id: s for s in (StrategyConfig(**row) for row in
            json.loads((root / "config/scenarios/naveide.json").read_text(encoding="utf-8")))}
    for scenario_id, changes in (overrides or {}).items():
        base[scenario_id] = replace(base[scenario_id], **changes)
    strategies, prepared = {}, {}
    for spec in settings["strategies"]:
        sid = spec["id"]
        if only is not None and sid not in only:
            continue
        if "staged_config" in spec:
            strategy = load_staged_strategy(root / spec["staged_config"], list(base.values()))
            data, audit = staged.prepare(active, profile, strategy, cfg)
        else:
            strategy = base[spec["scenario"]]
            if strategy.technology == "semi_closed":
                data, audit = semi_closed.prepare(active, profile, strategy, strategy.model_config(cfg))
            elif strategy.technology == "submerged":
                data, audit = submerged.prepare(active, profile, strategy, cfg)
            else:
                data, audit = conventional.prepare(active, profile, strategy), pd.DataFrame()
        strategies[sid], prepared[sid] = strategy, (data, audit)
    params = inp["params"]
    site_key = inp["site_key"]
    lice = pd.to_numeric(inp["site"].set_index("date")["adult_female_lice"], errors="coerce")
    return dict(root=root, settings=settings, site_key=site_key, entry=inp["entry"], cfg=cfg,
                cycle=inp["cycle"], strategies=strategies, prepared=prepared,
                staged={sid: pg.is_staged(s) for sid, s in strategies.items()}, plan=None,
                params=params, basis=skeleton.basis(params), lice=lice,
                fallow_weeks=value(params, f"sites.{site_key}.fallow_weeks"),
                protected_t=value(params, f"sites.{site_key}.red_area_capacity_cut_share") * cfg.site_mab_kg / 1000)


def parse_rule(key):
    sid, t, h = key.split("|")
    return sid, (None if int(t) == 0 else float(t)), float(h)


def outcome(ctx, key):
    """Simulate and price one rule; the compact result kept for the partial budget."""
    sid, t, h = parse_rule(key)
    point, g, book, s, cfg, rows, skel = pg.price(ctx, sid, t, h, keep=True)
    if not point["admissible"]:
        return dict(admissible=False)
    return dict(admissible=True, skel=skel, production_weeks=int(len(g)),
                treatment_weeks=int((g.treatment_coverage.fillna(0) > 0).sum()),
                survival=round(float(100 * g.harvested_fish.sum() / cfg.initial_fish), 2),
                treatment_deaths=round(float(100 * g.treatment_deaths.sum() / cfg.initial_fish), 2),
                gutted_t=round(float(point["gutted_kg"]) / 1000, 1))


# ---------------------------------------------------------------------------
# Process-pool workers: each worker loads the case inputs once.
_W = {}


def init_worker(root, site_key, cycle_id):
    _W["inp"] = case_inputs(root, site_key, cycle_id)


def outcome_with_fallback(ctx, key, harvest_weights):
    """The rule's outcome; if the cohort breaches MAB or density (or is not harvested) under
    this borrowed cycle, the farmer harvests earlier: the highest lower harvest weight of the
    same rule that works. `fallback` records the rule actually used."""
    out = outcome(ctx, key)
    if out["admissible"]:
        return out
    sid, t, h = parse_rule(key)
    for lower in sorted((x for x in harvest_weights if x < h), reverse=True):
        k2 = pg.key(sid, t, lower)
        alt = outcome(ctx, k2)
        if alt["admissible"]:
            return dict(alt, fallback=k2)
    return out


def scenario_task(job):
    """One borrowed cycle under one assumption variant: (variant, cycle id, {strategy: outcome})."""
    variant, cycle_id, frame, keys, overrides = job
    only = [parse_rule(k)[0] for k in keys]
    ctx = context(_W["inp"], borrowed(_W["inp"]["active"], frame), overrides, only)
    weights = _W["inp"]["settings"]["harvest_weights_kg"]
    return variant, cycle_id, {parse_rule(k)[0]: outcome_with_fallback(ctx, k, weights) for k in keys}
