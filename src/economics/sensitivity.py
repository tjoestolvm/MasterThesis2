"""Sensitivity analysis on the economic layer: main-assumption cases, price factors and switching values.

config/economics/sensitivity.json holds
  cases    the main assumptions of the thesis (Section 6.6), economic (a factor level or parameter overrides;
           biology unchanged) or biological (run by run_assumption_sensitivity.py), each with one alternative or
           a low and a high alternative (expand_cases),
  factors  groups of parameters scaled by one multiplier k (k = level value / base value of the factor's
           reference parameter, or the level's multiplier). A factor with a low and/or high level is a price
           factor (each level one at a time, biology unchanged); a factor with "switching" also gets its
           switching value: the k (or reference value) at which an alternative costs the same as conventional.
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
    """Cases and factors from the sensitivity file, checked for consistency."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    factors = {f["id"]: f for f in spec["factors"]}
    if len(factors) != len(spec["factors"]):
        raise ValueError("Sensitivity factor IDs must be unique")
    for f in spec["factors"]:
        if not any(level in f for level in LEVELS) and "switching" not in f:
            raise ValueError(f"Factor {f['id']}: needs a low or high level, or a switching rule")
        for level in LEVELS:
            if level in f and ("multiplier" in f[level]) == ("value" in f[level]):
                raise ValueError(f"Factor {f['id']} {level}: give either 'multiplier' or 'value'")
        switching = f.get("switching", "linear")
        if switching != "linear" and set(switching) != {"grid"}:
            raise ValueError(f"Factor {f['id']}: switching must be 'linear' or {{'grid': [start, stop, step]}}")
    cases = expand_cases(spec)
    if len({c["id"] for c in cases} | set(factors) | {"base"}) != len(cases) + len(factors) + 1:
        raise ValueError("Case IDs must be unique, differ from the factor IDs and not be 'base'")
    for c in cases:
        kinds = [k for k in ("economic", "biology") if k in c]
        if len(kinds) != 1:
            raise ValueError(f"Case {c['id']}: give either 'economic' or 'biology'")
        economic = c.get("economic", {})
        if "economic" in c and ("factor" in economic) == ("set" in economic):
            raise ValueError(f"Case {c['id']}: an economic case gives either a factor level or 'set'")
        if "factor" in economic and (economic["factor"] not in factors or economic.get("level") not in factors[economic["factor"]]):
            raise KeyError(f"Case {c['id']}: factor {economic['factor']} has no level '{economic.get('level')}'")
        biology = c.get("biology", {})
        unknown = set(biology) - {"lice_exposure_power", "closed_mortality", "open_mortality"}
        bad_mortality = biology.get("closed_mortality", 0) != "as_open" and not isinstance(biology.get("closed_mortality", 0), (int, float))
        if unknown or ("biology" in c and not biology) or any(v is None for v in biology.values()) or bad_mortality:
            raise ValueError(f"Case {c['id']}: biological changes must be known and given a value ({sorted(biology)})")
    return spec


def expand_cases(spec):
    """The cases one at a time: a case with a 'low' and/or 'high' alternative becomes <id>_low and <id>_high
    (label '<label>: <level label>', with the level's 'economic' or 'biology' change), others are kept."""
    out = []
    for c in spec.get("cases", []):
        levels = [lv for lv in LEVELS if lv in c]
        if not levels:
            out.append(c)
            continue
        shared = {k: v for k, v in c.items() if k not in LEVELS}
        out += [dict(shared, **{k: v for k, v in c[lv].items() if k != "label"}, id=f"{c['id']}_{lv}",
                     label=f"{c['label']}: {c[lv]['label']}", level=lv, case=c["id"]) for lv in levels]
    return out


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
    """[(case_id, params)]: base, then every price-factor level one at a time."""
    out = [("base", params)]
    for f in spec["factors"]:
        out += [(f"{f['id']}_{level}", apply_level(params, f, level)) for level in LEVELS if level in f]
    return out


def case_parameters(params, spec, case):
    """Parameters of one main-assumption case (None or a biology case: the base parameters)."""
    economic = (case or {}).get("economic")
    if not economic:
        return params
    if "factor" in economic:
        factor = next(f for f in spec["factors"] if f["id"] == economic["factor"])
        return apply_level(params, factor, economic["level"])
    out, note = dict(params), f"Sensitivity case {case['id']}: {case['label']}"
    for name, new in economic["set"].items():
        if name not in out:
            raise KeyError(f"Sensitivity case {case['id']}: unknown parameter {name}")
        out[name] = replace(out[name], value=new, status="scenario", source=note)
    return out


def costs(rows, plants, params, cut_capacity_t):
    """{scenario_id: evaluate(...)} for one cycle's economic input rows under params.

    cut_capacity_t: the site's holder cut capacity usable in closed units (t; see ledger)."""
    fallow = value(params, "fallow_weeks")
    return {sid: evaluate(ledger(g, plants[sid], params, fallow, cut_capacity_t), params)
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


def run_cycle(rows, plants, params, spec, cut_capacity_t):
    """All cases and switching values for one cycle.

    Returns (cases frame: one row per case and strategy; switching frame: one row per factor and
    alternative strategy with the base gap, the slope of the gap in k (linear factors) and the
    switching value as multiplier and in the reference parameter's unit).
    """
    case_rows, results = [], {}
    for case_id, p in cases(params, spec):
        results[case_id] = costs(rows, plants, p, cut_capacity_t)
        case_rows += [dict(case_id=case_id, scenario_id=sid, **{k: r[k] for k in KEEP})
                      for sid, r in results[case_id].items()]
    base = _gaps(results["base"])
    switching = []
    for f in spec["factors"]:
        if "switching" not in f:
            continue
        reference = value(params, f["reference"])
        rule = f["switching"]
        if rule == "linear":
            doubled = _gaps(costs(rows, plants, scaled(params, f["parameters"], 2.0, "switching"), cut_capacity_t))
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
                                          cut_capacity_t)).items():
                    curves[sid].append(g)
            for sid, g in base.items():
                x = grid_switch(grid, curves[sid], reference)
                switching.append(dict(factor=f["id"], scenario_id=sid, gap_base=g, slope_nok_per_kg=np.nan,
                                      switching_multiplier=x / reference, switching_value=x))
    return pd.DataFrame(case_rows), pd.DataFrame(switching)
