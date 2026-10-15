"""EAV optimisation of the weight rule: harvest weight for every strategy, and transfer
weight for staged strategies, at one site and observed cycle.

Every rule on the configured grid is simulated with the unchanged biological engine and
priced with the unchanged economic ledger. For a fixed rule the cash flows do not depend
on the salmon price, so EAV(p) = annuity(p x PV kg gutted - PV costs): one evaluation per
rule gives the optimum at every price. Only rules whose cohort is fully harvested within
the input period, without a capacity breach, are admissible.
"""
from dataclasses import replace
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from aquaculture_model import ModelConfig, detect_cycles
from aquaculture_model.harvest import run_operational
from aquaculture_model.io import load_site_data
from economics.cashflows import CATEGORIES, evaluate, ledger
from economics.metrics import equivalent_annual
from economics.parameters import load_parameters, value
from production_strategies import conventional, semi_closed, staged, submerged
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.economic_input import economic_input
from scenarios.runner import extension_weeks

PARAMETER_FILES = ["config/economics/shared.json", "config/economics/technologies.json",
                   "config/economics/sites.json"]


def load_settings(root):
    return json.loads((Path(root) / "config/optimisation.json").read_text(encoding="utf-8"))


def build_context(root, site_key, cycle_id):
    """Everything that does not depend on the rule: inputs, prepared exposure, parameters."""
    root = Path(root)
    settings = load_settings(root)
    entry = json.loads((root / "config/sites.json").read_text(encoding="utf-8"))[site_key]
    setup = json.loads((root / entry["setup"]).read_text(encoding="utf-8"))
    cfg = replace(ModelConfig(), locality_id=entry["locality_id"], **setup, harvest_policy="whole_cohort")
    site = load_site_data(root / entry["lusedata"], cfg.locality_id)
    profile = pd.read_csv(root / entry["preventlice"], parse_dates=["date"])
    cycles = detect_cycles(site)
    cycle = cycles.loc[cycles.cycle_id.eq(cycle_id) & cycles.complete_cycle]
    if cycle.empty:
        raise ValueError(f"{site_key}: cycle {cycle_id} is not an observed complete cycle")
    cycle = cycle.iloc[0]
    active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
    active = pd.concat([active, extension_weeks(site, profile, cycle, settings["max_extension_weeks"])],
                       ignore_index=True)
    active["beyond_observed_fallow"] = active.date.gt(cycle.cycle_last_active_week)
    base = {s.scenario_id: s for s in (StrategyConfig(**row) for row in
            json.loads((root / "config/scenarios/naveide.json").read_text(encoding="utf-8")))}
    strategies, prepared = {}, {}
    for spec in settings["strategies"]:
        sid = spec["id"]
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
    params = load_parameters(*(root / p for p in PARAMETER_FILES))
    lice = pd.to_numeric(site.set_index("date")["adult_female_lice"], errors="coerce")
    return dict(root=root, settings=settings, site_key=site_key, entry=entry, cfg=cfg, cycle=cycle,
                strategies=strategies, prepared=prepared, params=params, lice=lice,
                fallow_weeks=value(params, f"sites.{site_key}.fallow_weeks"),
                protected_t=value(params, f"sites.{site_key}.red_area_capacity_cut_share") * cfg.site_mab_kg / 1000)


def is_staged(strategy):
    return strategy.technology == "staged"


def rules(ctx):
    """(strategy id, transfer weight g or None, harvest weight kg) for every grid rule."""
    s = ctx["settings"]
    out = []
    for sid, strategy in ctx["strategies"].items():
        for h in s["harvest_weights_kg"]:
            if is_staged(strategy):
                out += [(sid, t, h) for t in s["transfer_weights_g"] if t < h * 1000]
            else:
                out.append((sid, None, h))
    return out


def key(sid, transfer_g, harvest_kg):
    return f"{sid}|{0 if transfer_g is None else int(transfer_g)}|{harvest_kg:g}"


def plant(strategy, cfg):
    if is_staged(strategy):
        configs = strategy.stage_configs(cfg)
        return [(strategy.nursery.technology, configs["nursery"].cages),
                (strategy.growout.technology, configs["growout"].cages)]
    return [(strategy.technology, strategy.model_config(cfg).cages)]


def simulate(ctx, sid, transfer_g, harvest_kg):
    """Biology for one rule: weekly site results and the policy summary."""
    cfg = replace(ctx["cfg"], harvest_weight_g=harvest_kg * 1000)
    strategy = ctx["strategies"][sid]
    data, _ = ctx["prepared"][sid]
    if is_staged(strategy):
        strategy = replace(strategy, transfer_weight_g=float(transfer_g))
        result, summary = staged.run(data, strategy, cfg)
    else:
        result, summary = run_operational(data, strategy.model_config(cfg))
    result = result.copy()
    result["scenario_id"] = sid
    result["beyond_observed_fallow"] = result.date.gt(ctx["cycle"].cycle_last_active_week)
    return result, summary.iloc[0], strategy, cfg


def lice_share(ctx, sid):
    audit = ctx["prepared"][sid][1]
    if not audit.empty and "retained_lice_share" in audit and audit.retained_lice_share.notna().any():
        return float(audit.retained_lice_share.dropna().iloc[0])
    return float("nan")


def price(ctx, sid, transfer_g, harvest_kg, *, keep=False):
    """Simulate and price one rule; `keep` also returns the weekly ledger and results."""
    result, summary, strategy, cfg = simulate(ctx, sid, transfer_g, harvest_kg)
    inputs = pd.DataFrame([dict(scenario_id=sid, initial_fish=cfg.initial_fish,
                                retained_lice_share=lice_share(ctx, sid))])
    rows = economic_input(result, inputs, [strategy], cfg, site_lice=ctx["lice"])
    book = ledger(rows, plant(strategy, cfg), ctx["params"], ctx["fallow_weeks"], ctx["protected_t"])
    ev = evaluate(book, ctx["params"])
    admissible = summary.policy_status == "harvested" and ev["status"] == "harvested"
    point = dict(key=key(sid, transfer_g, harvest_kg), strategy=sid, transfer_g=transfer_g, harvest_kg=harvest_kg,
                 policy_status=summary.policy_status, admissible=bool(admissible),
                 pv_cost_nok=ev["pv_cost_nok"], pv_gutted_kg=ev["pv_gutted_kg"], cycle_weeks=ev["cycle_weeks"],
                 production_weeks=ev["production_weeks"], lcop=ev["lcop_nok_per_kg_gutted"],
                 gutted_kg=float(book.gutted_kg.sum()),
                 total_cost_nok=float(book[CATEGORIES].to_numpy().sum()),
                 harvest_weight_realised_kg=float(summary.harvest_mean_weight_kg) if admissible else float("nan"))
    return (point, result, book, summary, cfg) if keep else point


def eav(point, price_nok, r):
    if not point["admissible"]:
        return -math.inf
    return equivalent_annual(price_nok * point["pv_gutted_kg"] - point["pv_cost_nok"], r, point["cycle_weeks"]) / 1e6


def optima(grid, prices, r):
    """{strategy: {price: key of the EAV-maximising admissible rule}}."""
    out = {}
    for sid, g in grid.groupby("strategy", sort=False):
        points = g.to_dict("records")
        out[sid] = {}
        for p in prices:
            values = [eav(pt, p, r) for pt in points]
            best = int(np.argmax(values))
            out[sid][str(p)] = points[best]["key"] if math.isfinite(values[best]) else None
    return out


# ---------------------------------------------------------------------------
# Process-pool workers: each worker builds the context once.
_WORKER = {}


def init_worker(root, site_key, cycle_id):
    _WORKER["ctx"] = build_context(root, site_key, cycle_id)


def price_task(rule):
    return price(_WORKER["ctx"], *rule)
