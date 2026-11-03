"""One-at-a-time sensitivity cases on top of the base economic evaluation."""
from dataclasses import replace
import json
from pathlib import Path
import pandas as pd
from .cashflows import ledger, evaluate
from .parameters import value


def load_cases(path):
    cases = json.loads(Path(path).read_text(encoding="utf-8"))["cases"]
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Sensitivity case IDs must be unique")
    for case in cases:
        case.setdefault("parameters", {})
        case.setdefault("units", {})
        unknown = set(case["units"]) - {"conventional", "submerged", "semi_closed"}
        if unknown:
            raise KeyError(f"Sensitivity case {case['id']}: unknown technology {sorted(unknown)}")
    return cases


def apply_case(params, case):
    """Copy of params with the case's overrides; unknown names fail explicitly."""
    out = dict(params)
    for name, new in case["parameters"].items():
        if name not in out:
            raise KeyError(f"Sensitivity case {case['id']}: unknown parameter {name}")
        out[name] = replace(out[name], value=new, status="scenario",
                            source=f"Sensitivity case {case['id']}: {case['label']}")
    return out


def run_cases(rows, plant, params, cases, production_area):
    """Base plus each case: LCOP and EAV per scenario, in long format.

    Fallow and the red-area capacity cut of the cycle's production area are read from the
    case's parameters, so a case may override them. A case's 'units' replace the number of
    units of a technology wherever it is used (full cycle or nursery).
    """
    results = []
    for case in [{"id": "base", "label": "Base case", "parameters": {}, "units": {}}, *cases]:
        p = apply_case(params, case)
        fallow = value(p, "fallow_weeks")
        red_cut_share = value(p, f"red_area_capacity_cut_share.po{production_area}")
        for scenario_id, g in rows.groupby("scenario_id", sort=False):
            installed = [(t, case["units"].get(t, n)) for t, n in plant[scenario_id]]
            results.append(dict(case_id=case["id"], case=case["label"], scenario_id=scenario_id,
                                **evaluate(ledger(g, installed, p, fallow, red_cut_share), p)))
    return pd.DataFrame(results)
