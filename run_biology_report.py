"""Biology page: when each strategy transfers, harvests and treats (no economics re-run here).

For every case cycle in config/partial_budget_model.json the strategies are simulated again
with the fixed rule (and the same fallback to a lower harvest weight as the model), under four
lice situations: the case's own observed treatments and the borrowed cycles nearest the 10 %,
50 % and 90 % quantiles of treatment weeks per year. outcomes.pkl keeps no weekly series, so
the weeks are simulated here (about a second per strategy). The dLCOP shown per strategy is
read from results.json (run_partial_budget_model.py), so run that first.

Writes outputs/partial_budget_model/biology.html
"""
import json
import sys
from datetime import datetime
from multiprocessing import Pool, cpu_count
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from optimisation import policy_grid as pg
from partial_budget_model import engine, library

OUT_DIR = ROOT / "outputs/partial_budget_model"
PAGE = OUT_DIR / "biology.html"
SETTINGS = ROOT / "config/partial_budget_model.json"

STRATEGIES = [("conventional_matched", "Åpen merd", "ink"), ("submerged", "Nedsenkbar", "#2a78d6"),
              ("semi_closed", "Semi-lukket", "#1baf7a"), ("semi_closed_to_open", "Semi-lukket → åpen", "#eb6834"),
              ("semi_closed_to_submerged", "Semi-lukket → nedsenkbar", "#6250d6")]
TYPES = {"mechanical": ("Mekanisk", "#c47a1d"), "thermal": ("Termisk", "#d6453d"),
         "freshwater": ("Ferskvann", "#2a9fd6"), "hydrogen_peroxide": ("Hydrogenperoksid", "#9b59b6"),
         "medicinal": ("Medikamentell", "#2e8b57"), "unresolved": ("Ukjent", "#8a8984")}
QUANTILES = [(.1, "Lite lus"), (.5, "Typisk"), (.9, "Mye lus")]


def situations(r):
    """[(label, scenario index)]: the case's own cycle and the borrowed cycles nearest the quantiles."""
    b = np.array([s["burden"] for s in r["scenarios"]], float)
    out = [("Egen syklus", 0)]
    for q, name in QUANTILES:
        target = np.quantile(b[1:], q)
        out.append((f"{name} ({q:.0%})".replace(".", ","), 1 + int(np.argmin(np.abs(b[1:] - target)))))
    return out


def simulate_rule(ctx, sid, rule, weights):
    """The fixed rule, or the highest lower harvest weight that works (as engine.outcome_with_fallback)."""
    staged = pg.is_staged(ctx["strategies"][sid])
    t = float(rule["transfer_weight_g"]) if staged else None
    for h in [rule["harvest_weight_kg"]] + sorted((x for x in weights if x < rule["harvest_weight_kg"]), reverse=True):
        point, g, book, s, cfg, rows, skel = pg.price(ctx, sid, t, h, keep=True)
        if point["admissible"]:
            return h, g, s, cfg, rows
    return None


def week_of(date, stocked):
    return int(round((date - stocked).days / 7))


def series(ctx, sid, rule, weights):
    found = simulate_rule(ctx, sid, rule, weights)
    if found is None:
        return None
    h, g, s, cfg, rows = found
    g = g.sort_values("date").reset_index(drop=True)
    stocked = g.date.min()
    stage = g["stage"].fillna("") if "stage" in g else None
    treatments = [dict(week=week_of(pd.Timestamp(t["date"]), stocked), date=t["date"], stage=t["stage"], types=t["types"], coverage=t["coverage"],
                       deaths=t["deaths"], fasting=t["fasting_days"])
                  for t in pg.treatment_log(g, rows)]
    transfer = None
    if "transfer_date" in s and isinstance(s.get("transfer_status"), str) and s.transfer_status == "transferred":
        transfer = dict(week=week_of(s.transfer_date, stocked), date=f"{s.transfer_date:%Y-%m-%d}",
                        weight=round(float(s.transfer_weight_kg), 3))
    return dict(
        harvest_kg_rule=h,
        weight=[round(cfg.initial_weight_g / 1000, 3), *(round(v / 1000, 3) for v in g.weight_end_g)],
        temperature=[round(float(v), 2) for v in g.temperature_c],
        nursery_weeks=int(stage.eq("nursery").sum()) if stage is not None else 0,
        harvest=dict(week=week_of(s.harvest_date, stocked), date=f"{s.harvest_date:%Y-%m-%d}",
                     weight=round(float(s.harvest_mean_weight_kg), 3)),
        transfer=transfer, treatments=treatments,
        survival=round(float(100 * g.harvested_fish.sum() / cfg.initial_fish), 1),
        treatment_deaths=round(float(100 * g.treatment_deaths.sum() / cfg.initial_fish), 2))


def case_task(job):
    """All situations of one case cycle: {site, cycle, situations: [...]}."""
    r, picks, frames, s = job
    inp = engine.case_inputs(ROOT, r["site"], r["cycle"])
    weights = inp["settings"]["harvest_weights_kg"]
    sids = [sid for sid, _, _ in STRATEGIES]
    out = []
    for name, idx in picks:
        sc = r["scenarios"][idx]
        active = inp["active"] if idx == 0 else engine.borrowed(inp["active"], frames[sc["id"]])
        ctx = engine.context(inp, active)
        strategies = {}
        for sid in sids:
            data = series(ctx, sid, s["rule"], weights)
            if data is not None and sid != r["baseline"]:
                data["d_lcop"] = r["econ"]["base"][sid]["d"][idx]
            if data is not None and sid == r["baseline"]:
                data["lcop"] = r["lcop_open"][idx]
            strategies[sid] = data
        out.append(dict(label=name, source=sc["name"], source_stocked=sc["stocked"], burden=sc["burden"],
                        treatment_weeks=sc["treatment_weeks"], weeks=sc["weeks"], strategies=strategies))
    print(f"  {r['name']} {r['cycle']}: {len(out)} situations")
    return dict(key=f"{r['site']}_{r['cycle']}", label=f"{r['name']} {r['cycle']}", po=r["production_area"],
                stocked=r["stocked"], borrowed=len(r["scenarios"]) - 1, situations=out)


def main():
    s = json.loads(SETTINGS.read_text(encoding="utf-8"))
    runs = []
    for site_key, cycle in s["runs"]:
        f = OUT_DIR / site_key / f"cycle_{cycle}" / "results.json"
        if f.is_file():
            runs.append(json.loads(f.read_text(encoding="utf-8")))
    if not runs:
        raise SystemExit("No results; run run_partial_budget_model.py first")
    _, weeks = library.build(ROOT, s)
    jobs = []
    for r in runs:
        picks = situations(r)
        frames = {r["scenarios"][i]["id"]: weeks[r["scenarios"][i]["id"]] for _, i in picks if i > 0}
        jobs.append((r, picks, frames, s))
    print(f"Simulating {len(jobs)} case cycles")
    with Pool(min(len(jobs), max(1, cpu_count() - 1))) as pool:
        cases = pool.map(case_task, jobs)
    data = dict(created=f"{datetime.now():%d.%m.%Y %H:%M}", rule=dict(harvest_kg=s["rule"]["harvest_weight_kg"],
                transfer_g=s["rule"]["transfer_weight_g"]), fasting_dd=s["model"]["harvest_fasting_degree_days"],
                strategies=[dict(id=i, name=n, color=c) for i, n, c in STRATEGIES],
                types={k: dict(label=n, color=c) for k, (n, c) in TYPES.items()}, cases=cases)
    template = (ROOT / "src/partial_budget_model/biology_template.html").read_text(encoding="utf-8")
    PAGE.write_text(template.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))),
                    encoding="utf-8")
    print(f"Page: {PAGE}")


if __name__ == "__main__":
    main()
