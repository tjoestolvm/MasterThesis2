"""Sensitivity analysis on the economic layer: factors, scenarios and switching values.

A factor scales a group of parameters by one multiplier k (config/economics/sensitivity.json):
k = level value / base value of the factor's reference parameter, or the level's multiplier.
Each factor has a low and/or a high level (one at a time: the tornado), scenarios combine levels,
and the switching value is the k (or reference value) at which an alternative costs the same as
conventional production. Biology is unchanged: every case prices the same economic input rows.
"""
from dataclasses import replace
from fnmatch import fnmatchcase
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from .cashflows import ledger, evaluate
from .parameters import value

LEVELS = ("low", "high")
KEEP = ["lcop_nok_per_kg_round", "pv_cost_nok", "pv_round_kg", "cycle_weeks", "round_t_per_year", "status"]


def load_spec(path):
    """Factors and scenarios from the sensitivity file, checked for consistency."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    factors = {f["id"]: f for f in spec["factors"]}
    if len(factors) != len(spec["factors"]):
        raise ValueError("Sensitivity factor IDs must be unique")
    for f in spec["factors"]:
        if not any(level in f for level in LEVELS):
            raise ValueError(f"Factor {f['id']}: needs a low or a high level")
        for level in LEVELS:
            if level in f and ("multiplier" in f[level]) == ("value" in f[level]):
                raise ValueError(f"Factor {f['id']} {level}: give either 'multiplier' or 'value'")
        switching = f.get("switching", "linear")
        if switching != "linear" and set(switching) != {"grid"}:
            raise ValueError(f"Factor {f['id']}: switching must be 'linear' or {{'grid': [start, stop, step]}}")
    scenarios = spec.get("scenarios", [])
    if len({s["id"] for s in scenarios} | set(factors)) != len(scenarios) + len(factors):
        raise ValueError("Scenario IDs must be unique and differ from the factor IDs")
    for s in scenarios:
        for fid, level in s["levels"].items():
            if fid not in factors or level not in factors[fid]:
                raise KeyError(f"Scenario {s['id']}: factor {fid} has no level '{level}'")
    return spec


def scaled(params, patterns, k, note):
    """Copy of params with every parameter matching one of the patterns multiplied by k."""
    out = dict(params)
    for pattern in patterns:
        names = [n for n in params if fnmatchcase(n, pattern)]
        if not names:
            raise KeyError(f"Sensitivity: pattern {pattern} matches no parameter")
        for n in names:
            out[n] = replace(params[n], value=params[n].value * k, status="scenario", source=note)
    return out


def multiplier(params, factor, level):
    """k of a factor level relative to the current parameters."""
    spec = factor[level]
    return spec["multiplier"] if "multiplier" in spec else spec["value"] / value(params, factor["reference"])


def apply_level(params, factor, level):
    """Copy of params with one factor at one level (its scaling plus any explicit overrides)."""
    note = f"Sensitivity {factor['id']} {level}: {factor[level]['label']}"
    out = scaled(params, factor["parameters"], multiplier(params, factor, level), note)
    for name, new in factor[level].get("set", {}).items():
        if name not in out:
            raise KeyError(f"Sensitivity {factor['id']} {level}: unknown parameter {name}")
        out[name] = replace(out[name], value=new, status="scenario", source=note)
    return out


def cases(params, spec):
    """[(case_id, params)]: base, every factor level one at a time, then the scenarios."""
    out = [("base", params)]
    factors = {f["id"]: f for f in spec["factors"]}
    for f in spec["factors"]:
        out += [(f"{f['id']}_{level}", apply_level(params, f, level)) for level in LEVELS if level in f]
    for s in spec.get("scenarios", []):
        p = params
        for fid, level in s["levels"].items():
            p = apply_level(p, factors[fid], level)
        out.append((s["id"], p))
    return out


def costs(rows, plants, params, production_area):
    """{scenario_id: evaluate(...)} for one cycle's economic input rows under params."""
    fallow = value(params, "fallow_weeks")
    red_cut_share = value(params, f"red_area_capacity_cut_share.po{production_area}")
    return {sid: evaluate(ledger(g, plants[sid], params, fallow, red_cut_share), params)
            for sid, g in rows.groupby("scenario_id", sort=False)}


def _gaps(result):
    conv = result["conventional"]["lcop_nok_per_kg_round"]
    return {sid: r["lcop_nok_per_kg_round"] - conv for sid, r in result.items() if sid != "conventional"}


def linear_switch(gap_base, slope):
    """k at which gap(k) = gap_base + slope (k - 1) is zero; inf if never reached at k >= 0."""
    if abs(slope) < 1e-9:
        return math.inf
    k = 1.0 - gap_base / slope
    return k if k >= 0 else math.inf


def grid_switch(values, gaps, base):
    """Reference value where the gap curve crosses zero (linear interpolation), the crossing nearest
    to the base value; inf if the gap keeps its sign over the whole grid."""
    crossings = []
    for (x0, y0), (x1, y1) in zip(zip(values, gaps), zip(values[1:], gaps[1:])):
        if y0 == 0:
            crossings.append(x0)
        elif y0 * y1 < 0:
            crossings.append(x0 + (x1 - x0) * y0 / (y0 - y1))
    if gaps[-1] == 0:
        crossings.append(values[-1])
    return min(crossings, key=lambda x: abs(x - base)) if crossings else math.inf


def run_cycle(rows, plants, params, spec, production_area):
    """All cases and switching values for one cycle.

    Returns (cases frame: one row per case and strategy; switching frame: one row per factor and
    alternative strategy with the base gap, the slope of the gap in k (linear factors) and the
    switching value as multiplier and in the reference parameter's unit).
    """
    case_rows, results = [], {}
    for case_id, p in cases(params, spec):
        results[case_id] = costs(rows, plants, p, production_area)
        case_rows += [dict(case_id=case_id, scenario_id=sid, **{k: r[k] for k in KEEP})
                      for sid, r in results[case_id].items()]
    base = _gaps(results["base"])
    switching = []
    for f in spec["factors"]:
        reference = value(params, f["reference"])
        rule = f.get("switching", "linear")
        if rule == "linear":
            doubled = _gaps(costs(rows, plants, scaled(params, f["parameters"], 2.0, "switching"), production_area))
            for sid, g in base.items():
                slope = doubled[sid] - g
                k = linear_switch(g, slope)
                switching.append(dict(factor=f["id"], scenario_id=sid, gap_base=g, slope_nok_per_kg=slope,
                                      switching_multiplier=k, switching_value=k * reference))
        else:
            start, stop, step = rule["grid"]
            grid = list(np.round(np.arange(start, stop + step / 2, step), 10))
            curves = {sid: [] for sid in base}
            for x in grid:
                for sid, g in _gaps(costs(rows, plants, scaled(params, f["parameters"], x / reference, "switching"),
                                          production_area)).items():
                    curves[sid].append(g)
            for sid, g in base.items():
                x = grid_switch(grid, curves[sid], reference)
                switching.append(dict(factor=f["id"], scenario_id=sid, gap_base=g, slope_nok_per_kg=np.nan,
                                      switching_multiplier=x / reference, switching_value=x))
    return pd.DataFrame(case_rows), pd.DataFrame(switching)
