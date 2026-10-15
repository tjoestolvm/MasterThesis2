"""EAV optimisation of the harvest and transfer weight rule for each site and cycle.

    python run_optimisation.py                 every run in config/optimisation.json
    python run_optimisation.py --site naveide --cycle 5

Writes outputs/optimisation/<site>/cycle_<N>/:
    grid.csv           every rule: admissibility, PV costs, PV kg gutted, cycle length, LCOP
    report_data.json   the grid (with present value per cost category), the optimal rule per
                       strategy at every price at base costs, the reference rule (5 kg, 1 kg),
                       weekly details and treatments for every admissible rule, and how
                       each strategy's treatments are derived; read by run_economic_report.py
    monte_carlo.json, monte_carlo_draws.csv
                       cost uncertainty (run_monte_carlo.py)
    run_manifest.json  status, settings and input hashes
"""
from datetime import datetime, timezone
from multiprocessing import Pool, cpu_count
from pathlib import Path
import argparse
import hashlib
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.cashflows import CATEGORIES
from economics.parameters import value
from optimisation.policy_grid import (build_context, describe_task, init_worker, key, lice_share, load_settings,
                                      num, optima, rules, PARAMETER_FILES)
from run_monte_carlo import write_monte_carlo

OUT = ROOT / "outputs/optimisation"


def treatment_rules(ctx):
    """How each strategy's treatment schedule is derived from the observed one."""
    out = {}
    for sid, (_, audit) in ctx["prepared"].items():
        eligible = audit.loc[audit.eligible.astype(bool)] if not audit.empty else audit
        by_stage = {}
        if not eligible.empty:
            stages = eligible["stage"] if "stage" in eligible else pd.Series("full_cycle", index=eligible.index)
            for stage, e in eligible.groupby(stages):
                by_stage[stage] = dict(eligible=int(len(e)), kept=int(e.retained.astype(bool).sum()))
        out[sid] = dict(retained_lice_share=num(lice_share(ctx, sid), 4), lice_episodes=by_stage)
    return out


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(site_key, cycle_id, processes):
    output = OUT / site_key / f"cycle_{cycle_id}"
    output.mkdir(parents=True, exist_ok=True)
    manifest = dict(status="running", started_utc=datetime.now(timezone.utc).isoformat(), site=site_key, cycle=cycle_id)
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    ctx = build_context(ROOT, site_key, cycle_id)
    settings = ctx["settings"]
    tasks = rules(ctx)
    with Pool(processes, initializer=init_worker, initargs=(str(ROOT), site_key, cycle_id)) as pool:
        described = pool.map(describe_task, tasks, chunksize=4)
    points = [p for p, _ in described]
    # Details for every admissible rule: cost sliders in the report can make any of them optimal.
    details = {p["key"]: d for p, d in described if d is not None}
    grid = pd.DataFrame(points)
    grid.to_csv(output / "grid.csv", index=False)
    r = value(ctx["params"], "discount_rate_real_annual")
    prices = settings["price_grid_nok_per_kg_gutted"]
    best = optima(grid, prices, r)
    ref = settings["reference_rule"]
    reference = {sid: key(sid, ref["transfer_weight_g"] if s.technology == "staged" else None, ref["harvest_weight_kg"])
                 for sid, s in ctx["strategies"].items()}
    cfg, cycle, entry = ctx["cfg"], ctx["cycle"], ctx["entry"]
    data = dict(
        key=f"{site_key}-{cycle_id}", site=site_key, name=entry["name"], locality_id=entry["locality_id"],
        cycle=int(cycle_id), stocked=cycle.cycle_start.strftime("%Y-%m-%d"),
        observed_fallow=cycle.observed_fallow_start.strftime("%Y-%m-%d"),
        mab_t=cfg.site_mab_kg / 1000, initial_fish=cfg.initial_fish, initial_weight_g=cfg.initial_weight_g,
        fallow_weeks=ctx["fallow_weeks"], discount_rate=r,
        harvest_weights_kg=settings["harvest_weights_kg"], transfer_weights_g=settings["transfer_weights_g"],
        prices=prices, default_price=settings["default_price_nok_per_kg_gutted"], reference_rule=ref,
        staged={sid: s.technology == "staged" for sid, s in ctx["strategies"].items()},
        grid=[dict(key=p["key"], strategy=p["strategy"], transfer_g=p["transfer_g"], harvest_kg=p["harvest_kg"],
                   admissible=p["admissible"], status=p["policy_status"], pv_cost=num(p["pv_cost_nok"], 0),
                   pv_kg=num(p["pv_gutted_kg"], 0), cycle_weeks=int(p["cycle_weeks"]), lcop=num(p["lcop"], 3),
                   pvc=[num(p[f"pv_{c}"], 0) for c in CATEGORIES])
              for p in points],
        optimum=best, reference=reference, details=details, treatment_rules=treatment_rules(ctx))
    (output / "report_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    inputs = [ROOT / "config/optimisation.json", ROOT / "config/sites.json", ROOT / entry["lusedata"],
              ROOT / entry["preventlice"], ROOT / cfg.growth_table_path, *(ROOT / p for p in PARAMETER_FILES),
              *sorted((ROOT / "src").rglob("*.py")), Path(__file__), ROOT / "run_monte_carlo.py"]
    write_monte_carlo(output, grid, settings, r)
    manifest.update(status="complete", finished_utc=datetime.now(timezone.utc).isoformat(), rules=len(points),
                    admissible=int(grid.admissible.sum()),
                    input_sha256={str(p.relative_to(ROOT)): sha256(p) for p in inputs})
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    p0 = str(settings["default_price_nok_per_kg_gutted"])
    print(f"{entry['name']}, cycle {cycle_id}: {len(points)} rules, {int(grid.admissible.sum())} admissible")
    for sid, by_price in best.items():
        k = by_price[p0]
        if k:
            d = grid.set_index("key").loc[k]
            transfer = "-" if pd.isna(d.transfer_g) else f"{d.transfer_g:g}"
            print(f"  {sid:28s} optimum at {p0} NOK/kg: transfer {transfer} g, "
                  f"harvest {d.harvest_kg:g} kg, LCOP {d.lcop:.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site")
    parser.add_argument("--cycle", type=int)
    parser.add_argument("--processes", type=int, default=max(1, cpu_count() - 1))
    args = parser.parse_args()
    runs = ([(args.site, args.cycle)] if args.site else
            [tuple(r) for r in load_settings(ROOT)["runs"]])
    for site_key, cycle_id in runs:
        run(site_key, cycle_id, args.processes)


if __name__ == "__main__":
    main()
