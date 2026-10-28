"""One-at-a-time sensitivity cases on top of the base economic evaluation."""
from dataclasses import replace
import json
from pathlib import Path
import pandas as pd
from .cashflows import ledger, evaluate
from .parameters import value


def load_cases(path, site):
    cases = json.loads(Path(path).read_text(encoding="utf-8"))["cases"]
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Sensitivity case IDs must be unique")
    for case in cases:
        case["parameters"] = {k.replace("{site}", site): v for k, v in case.get("parameters", {}).items()}
        case.setdefault("cages", {})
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


def run_cases(rows, plant, params, cases, site, *, fallow_name=None, red_name=None):
    """Base plus each case: LCOP and EAV per scenario, in long format.

    Site parameters (fallow, red-area capacity cut) are read from the case's parameters,
    so a case may override them. By default they are the site's own entries; a run can name
    shared ones instead (e.g. 'fallow_weeks', 'red_area_capacity_cut_share.po3').
    """
    results = []
    for case in [{"id": "base", "label": "Base case", "parameters": {}, "cages": {}}, *cases]:
        p = apply_case(params, case)
        fallow = value(p, fallow_name or f"sites.{site}.fallow_weeks")
        red_cut_share = value(p, red_name or f"sites.{site}.red_area_capacity_cut_share")
        for scenario_id, g in rows.groupby("scenario_id", sort=False):
            installed = plant[scenario_id]
            if scenario_id in case["cages"]:
                if len(installed) != 1:
                    raise ValueError("Cage overrides apply to full-cycle scenarios only")
                technology, cages = installed[0]
                new = case["cages"][scenario_id]
                installed = [(technology, new)]
                g = g.assign(treated_cages=g.treated_cages * new / cages)
            results.append(dict(case_id=case["id"], case=case["label"], scenario_id=scenario_id,
                                **evaluate(ledger(g, installed, p, fallow, red_cut_share), p)))
    return pd.DataFrame(results)
