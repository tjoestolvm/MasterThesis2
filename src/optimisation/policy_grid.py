"""EAV optimisation of the weight rule: harvest weight for every strategy, and transfer
weight for staged strategies, at one site and observed cycle.

Every rule on the configured grid is simulated with the unchanged biological engine and
priced with the unchanged economic ledger. For a fixed rule the cash flows do not depend
on the salmon price, so EAV(p) = annuity(p x PV kg gutted - PV costs): one evaluation per
rule gives the optimum at every price. Only rules whose cohort is fully harvested within
the input period, without a capacity breach, are admissible.

Costs enter EAV through their present value per cost group (pvg_<group>, see
economics.skeleton). A group scales with the product of its factors (feed price, capex of
one technology, ...), so cost scenarios (report sliders, Monte Carlo) need no new
simulation. Each admissible rule also keeps its economic skeleton, from which the report
rebuilds the ledger for another discount rate or other economic lives.
"""
from dataclasses import replace
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from aquaculture_model import ModelConfig, detect_cycles
from aquaculture_model.cage_harvest import harvest_fasting
from aquaculture_model.harvest import run_operational
from aquaculture_model.io import load_site_data
from economics.cashflows import CATEGORIES, evaluate, ledger
from economics.metrics import equivalent_annual
from economics.parameters import load_parameters, value
from economics import skeleton
from optimisation import treatment_plan
from production_strategies import conventional, semi_closed, staged, submerged
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.economic_input import economic_input
from scenarios.runner import extension_weeks

PARAMETER_FILES = ["config/economics/shared.json", "config/economics/technologies.json",
                   "config/economics/sites.json"]


def load_settings(root):
    return json.loads((Path(root) / "config/optimisation.json").read_text(encoding="utf-8"))


def build_context(root, site_key, cycle_id, plan=None):
    """Everything that does not depend on the rule: inputs, prepared exposure, parameters.

    plan: optional user treatment plan (optimisation.treatment_plan) applied on top of
    each strategy's prepared treatment schedule."""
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
    staged_ids = {sid: is_staged(s) for sid, s in strategies.items()}
    if plan is not None:
        if (plan["site"], int(plan["cycle"])) != (site_key, int(cycle_id)):
            raise ValueError(f"Treatment plan is for {plan['site']} cycle {plan['cycle']}, not {site_key} cycle {cycle_id}")
        prepared = treatment_plan.apply(prepared, staged_ids, plan)
    params = load_parameters(*(root / p for p in PARAMETER_FILES))
    lice = pd.to_numeric(site.set_index("date")["adult_female_lice"], errors="coerce")
    return dict(root=root, settings=settings, site_key=site_key, entry=entry, cfg=cfg, cycle=cycle,
                strategies=strategies, prepared=prepared, staged=staged_ids, plan=plan,
                params=params, basis=skeleton.basis(params), lice=lice,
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
    skel = skeleton.build(rows, plant(strategy, cfg), ctx["params"], ctx["fallow_weeks"], ctx["protected_t"])
    groups = skeleton.price(skel, ctx["basis"])
    if not math.isclose(groups["pv_cost"], ev["pv_cost_nok"], rel_tol=1e-6, abs_tol=1.0):
        raise RuntimeError(f"{sid}: skeleton PV {groups['pv_cost']:.0f} differs from ledger {ev['pv_cost_nok']:.0f}")
    admissible = summary.policy_status == "harvested" and ev["status"] == "harvested"
    point = dict(key=key(sid, transfer_g, harvest_kg), strategy=sid, transfer_g=transfer_g, harvest_kg=harvest_kg,
                 policy_status=summary.policy_status, admissible=bool(admissible),
                 pv_cost_nok=ev["pv_cost_nok"], pv_gutted_kg=ev["pv_gutted_kg"], cycle_weeks=ev["cycle_weeks"],
                 production_weeks=ev["production_weeks"], lcop=ev["lcop_nok_per_kg_gutted"],
                 gutted_kg=float(book.gutted_kg.sum()),
                 total_cost_nok=float(book[CATEGORIES].to_numpy().sum()),
                 harvest_weight_realised_kg=float(summary.harvest_mean_weight_kg) if admissible else float("nan"),
                 **{f"pvg_{g}": v for g, v in groups["pv"].items()})
    return (point, result, book, summary, cfg, rows, skel) if keep else point


def pv_cost(point, multipliers=None):
    """PV of costs, each cost group scaled by the product of its factors (1 when not given)."""
    if not multipliers:
        return point["pv_cost_nok"]
    return sum(point[f"pvg_{g}"] * skeleton.factor_product(g, multipliers) for g in skeleton.GROUPS)


def eav(point, price_nok, r, multipliers=None):
    if not point["admissible"]:
        return -math.inf
    npv = price_nok * point["pv_gutted_kg"] - pv_cost(point, multipliers)
    return equivalent_annual(npv, r, point["cycle_weeks"]) / 1e6


def optima(grid, prices, r, multipliers=None):
    """{strategy: {price: key of the EAV-maximising admissible rule}}."""
    out = {}
    for sid, g in grid.groupby("strategy", sort=False):
        points = g.to_dict("records")
        out[sid] = {}
        for p in prices:
            values = [eav(pt, p, r, multipliers) for pt in points]
            best = int(np.argmax(values))
            out[sid][str(p)] = points[best]["key"] if math.isfinite(values[best]) else None
    return out


def num(x, digits=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(x) else round(x, digits)


def treatment_log(g, rows):
    """One entry per week with a treatment in the simulated schedule of this rule.

    types: the biology's mortality categories (mechanical, thermal, freshwater,
    hydrogen_peroxide, medicinal, unresolved); cages: treated cages, which the
    treatment cost is charged on (one treatment of those cages per week).
    """
    cages = dict(zip(rows.date, rows.treated_cages))
    out = []
    for _, w in g.loc[g.treatment_count.fillna(0).gt(0)].iterrows():
        types = [c.strip() for c in str(w.get("treatment_mortality_categories") or "").split("|") if c.strip()]
        out.append(dict(date=w.date.strftime("%Y-%m-%d"), stage=w.get("stage") if isinstance(w.get("stage"), str) else "full_cycle",
                        types=types or ["unresolved"], events=int(w.treatment_count), coverage=num(w.treatment_coverage, 3),
                        cages=num(cages.get(w.date, 0.0), 2), deaths=num(w.treatment_deaths, 0),
                        fasting_days=num(w.fasting_days, 1),
                        assumed=int(w.get("treatment_mortality_unresolved_event_count", 0) or 0),
                        assumed_scope=int(w.get("treatment_assumed_coverage_event_count", 0) or 0)))
    return out


def describe(ctx, sid, transfer_g, harvest_kg):
    """Grid point plus, for admissible rules, the weekly series, costs, phase times,
    FCR and treatments the report shows for a selected rule."""
    point, g, book, s, cfg, rows, skel = price(ctx, sid, transfer_g, harvest_kg, keep=True)
    if not point["admissible"]:
        return point, None
    g = g.sort_values("date").reset_index(drop=True)
    stocked = g.date.min()
    stage = g["stage"].fillna("full_cycle") if "stage" in g else pd.Series("full_cycle", index=g.index)
    transfer = g.loc[g.get("transfer_occurred", pd.Series(False, index=g.index)).eq(True), "state_date"]
    totals = {c: float(book[c].sum()) for c in CATEGORIES}
    harvested_kg = float(g.harvested_biomass_kg.sum())
    stocked_kg = cfg.initial_fish * cfg.initial_weight_g / 1000
    feed_kg, growth_kg = float(g.feed_kg.sum()), float(g.biomass_growth_kg.sum())
    treatments = treatment_log(g, rows)
    steps = (pd.concat([pd.Series([stocked]), g.state_date]).diff().dropna().dt.days != 7)
    # Fasting days per fish (mean over the cohort), as in growth.weekly_growth_g: the treated
    # share q fasts max(treatment, operation) days, the rest the operation days (transfer or
    # whole-cohort harvest). Feeding days = production days minus fasting days.
    zero = pd.Series(0.0, index=g.index)
    q, d = g.treatment_coverage.fillna(0.0), g.fasting_days.fillna(0.0)
    op = np.maximum(g.get("transfer_fasting_days", zero).fillna(0.0),
                    np.where(g.harvest_fasting_cage_count.fillna(0) > 0,
                             [harvest_fasting(cfg, t) for t in g.temperature_c], 0.0))
    fasting = float(((1 - q) * op + q * np.maximum(d, op)).sum())
    fasting_treatment = float((q * d).sum())
    if steps.any():
        raise ValueError(f"{sid}: weekly series is not regular")
    detail = dict(
        key=point["key"], strategy=sid, transfer_g=transfer_g, harvest_kg=harvest_kg,
        status=s.policy_status, harvested=point["admissible"],
        # Weekly series from stocking: point i is i weeks after first_date (checked below).
        first_date=stocked.strftime("%Y-%m-%d"),
        weight_g=[round(cfg.initial_weight_g), *(round(v) for v in g.weight_end_g)],
        biomass_t=[round(stocked_kg / 1000), *(round(v / 1000) for v in g.biomass_end_kg)],
        harvest_date=pd.Timestamp(s.harvest_date).strftime("%Y-%m-%d") if pd.notna(s.harvest_date) else None,
        harvest_weight_kg=num(s.harvest_mean_weight_kg),
        transfer_date=transfer.iloc[0].strftime("%Y-%m-%d") if len(transfer) else None,
        nursery_weeks=int(stage.eq("nursery").sum()), growout_weeks=int(stage.eq("growout").sum()),
        production_weeks=len(g), fallow_weeks=int(book.phase.eq("fallow").sum()),
        fasting_days=num(fasting, 2), fasting_days_treatment=num(fasting_treatment, 2),
        feeding_days=num(7 * len(g) - fasting, 2),
        harvested_fish=num(g.harvested_fish.sum(), 0), harvested_live_t=num(harvested_kg / 1000, 1),
        survival_percent=num(100 * g.harvested_fish.sum() / cfg.initial_fish, 2),
        gutted_kg=point["gutted_kg"], costs=totals,
        # The report rebuilds costs, EAV and the cumulative cost curve from the skeleton
        # for the chosen cost multipliers, economic lives and discount rate.
        econ=skel,
        pv_gutted_kg=num(point["pv_gutted_kg"], 0), eav_cycle_weeks=int(point["cycle_weeks"]),
        # Biological FCR: feed per kg biomass grown (including fish that later died).
        # Economic FCR: feed per kg net production (harvested minus stocked biomass).
        feed_t=num(feed_kg / 1000, 1), biomass_growth_t=num(growth_kg / 1000, 1), stocked_t=num(stocked_kg / 1000, 1),
        dead_biomass_t=num(g.mortality_biomass_kg.sum() / 1000, 1),
        fcr_biological=num(feed_kg / growth_kg if growth_kg else float("nan"), 3),
        fcr_economic=num(feed_kg / (harvested_kg - stocked_kg) if harvested_kg > stocked_kg else float("nan"), 3),
        temperature_outside_table_weeks=int(g.get("growth_temperature_outside_table", pd.Series(False)).sum()),
        temperature_below_table_weeks=int(g.temperature_c.lt(5).sum()),
        temperature_above_table_weeks=int(g.temperature_c.gt(15).sum()),
        treatments=treatments, treatment_weeks=len(treatments),
        treated_cages=num(rows.treated_cages.sum(), 2), treatment_deaths=num(g.treatment_deaths.sum(), 0),
    )
    return point, detail


# ---------------------------------------------------------------------------
# Process-pool workers: each worker builds the context once.
_WORKER = {}


def init_worker(root, site_key, cycle_id, plan=None):
    _WORKER["ctx"] = build_context(root, site_key, cycle_id, plan)


def price_task(rule):
    return price(_WORKER["ctx"], *rule)


def describe_task(rule):
    return describe(_WORKER["ctx"], *rule)
