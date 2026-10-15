"""EAV optimisation of the harvest and transfer weight rule for each site and cycle.

    python run_optimisation.py                 every run in config/optimisation.json
    python run_optimisation.py --site naveide --cycle 5

Writes outputs/optimisation/<site>/cycle_<N>/:
    grid.csv           every rule: admissibility, PV costs, PV kg gutted, cycle length, LCOP
    report_data.json   the grid, the optimal rule per strategy at every price on the price
                       grid, the reference rule (5 kg, 1 kg) and full weekly details for
                       those rules; read by run_economic_report.py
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
from optimisation.policy_grid import (build_context, init_worker, key, load_settings, optima, price,
                                      price_task, rules, PARAMETER_FILES)

OUT = ROOT / "outputs/optimisation"


def num(x, digits=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(x) else round(x, digits)


def detail(ctx, sid, transfer_g, harvest_kg):
    """Weekly series, costs, phase times and FCR for one rule (for the report)."""
    point, g, book, s, cfg = price(ctx, sid, transfer_g, harvest_kg, keep=True)
    g = g.sort_values("date")
    stocked = g.date.min()
    stage = g["stage"].fillna("full_cycle") if "stage" in g else pd.Series("full_cycle", index=g.index)
    transfer = g.loc[g.get("transfer_occurred", pd.Series(False, index=g.index)).eq(True), "state_date"]
    totals = {c: float(book[c].sum()) for c in CATEGORIES}
    harvested_kg = float(g.harvested_biomass_kg.sum())
    stocked_kg = cfg.initial_fish * cfg.initial_weight_g / 1000
    feed_kg, growth_kg = float(g.feed_kg.sum()), float(g.biomass_growth_kg.sum())
    return dict(
        key=point["key"], strategy=sid, transfer_g=transfer_g, harvest_kg=harvest_kg,
        status=s.policy_status, harvested=point["admissible"],
        dates=[stocked.strftime("%Y-%m-%d"), *g.state_date.dt.strftime("%Y-%m-%d")],
        weight_kg=[num(cfg.initial_weight_g / 1000), *(num(v / 1000) for v in g.weight_end_g)],
        biomass_t=[num(stocked_kg / 1000, 1), *(num(v / 1000, 1) for v in g.biomass_end_kg)],
        harvest_date=pd.Timestamp(s.harvest_date).strftime("%Y-%m-%d") if pd.notna(s.harvest_date) else None,
        harvest_weight_kg=num(s.harvest_mean_weight_kg),
        transfer_date=transfer.iloc[0].strftime("%Y-%m-%d") if len(transfer) else None,
        nursery_weeks=int(stage.eq("nursery").sum()), growout_weeks=int(stage.eq("growout").sum()),
        production_weeks=len(g), fallow_weeks=int(book.phase.eq("fallow").sum()),
        harvested_fish=num(g.harvested_fish.sum(), 0), harvested_live_t=num(harvested_kg / 1000, 1),
        survival_percent=num(100 * g.harvested_fish.sum() / cfg.initial_fish, 2),
        gutted_kg=point["gutted_kg"], costs=totals, total_cost=sum(totals.values()),
        ledger_weeks=[int(t) for t in book.time_weeks],
        cumulative_cost=[num(v, 0) for v in book[CATEGORIES].sum(axis=1).cumsum()],
        lcop=num(point["lcop"]), pv_cost=num(point["pv_cost_nok"], 0), pv_gutted_kg=num(point["pv_gutted_kg"], 0),
        eav_cycle_weeks=int(point["cycle_weeks"]),
        # Biological FCR: feed per kg biomass grown (including fish that later died).
        # Economic FCR: feed per kg net production (harvested minus stocked biomass).
        feed_t=num(feed_kg / 1000, 1), biomass_growth_t=num(growth_kg / 1000, 1), stocked_t=num(stocked_kg / 1000, 1),
        dead_biomass_t=num(g.mortality_biomass_kg.sum() / 1000, 1),
        fcr_biological=num(feed_kg / growth_kg if growth_kg else float("nan"), 3),
        fcr_economic=num(feed_kg / (harvested_kg - stocked_kg) if harvested_kg > stocked_kg else float("nan"), 3),
        temperature_outside_table_weeks=int(g.get("growth_temperature_outside_table", pd.Series(False)).sum()),
        temperature_below_table_weeks=int(g.temperature_c.lt(5).sum()),
        temperature_above_table_weeks=int(g.temperature_c.gt(15).sum()),
    )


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
        points = pool.map(price_task, tasks, chunksize=4)
    grid = pd.DataFrame(points)
    grid.to_csv(output / "grid.csv", index=False)
    r = value(ctx["params"], "discount_rate_real_annual")
    prices = settings["price_grid_nok_per_kg_gutted"]
    best = optima(grid, prices, r)
    ref = settings["reference_rule"]
    reference = {sid: key(sid, ref["transfer_weight_g"] if s.technology == "staged" else None, ref["harvest_weight_kg"])
                 for sid, s in ctx["strategies"].items()}
    needed = {k for by_price in best.values() for k in by_price.values() if k} | set(reference.values())
    details = {}
    for k in sorted(needed):
        sid, t, h = k.split("|")
        details[k] = detail(ctx, sid, None if t == "0" else int(t), float(h))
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
                   pv_kg=num(p["pv_gutted_kg"], 0), cycle_weeks=int(p["cycle_weeks"]), lcop=num(p["lcop"], 3))
              for p in points],
        optimum=best, reference=reference, details=details)
    (output / "report_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    inputs = [ROOT / "config/optimisation.json", ROOT / "config/sites.json", ROOT / entry["lusedata"],
              ROOT / entry["preventlice"], ROOT / cfg.growth_table_path, *(ROOT / p for p in PARAMETER_FILES),
              *sorted((ROOT / "src").rglob("*.py")), Path(__file__)]
    manifest.update(status="complete", finished_utc=datetime.now(timezone.utc).isoformat(), rules=len(points),
                    admissible=int(grid.admissible.sum()),
                    input_sha256={str(p.relative_to(ROOT)): sha256(p) for p in inputs})
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    p0 = str(settings["default_price_nok_per_kg_gutted"])
    print(f"{entry['name']}, cycle {cycle_id}: {len(points)} rules, {int(grid.admissible.sum())} admissible")
    for sid, by_price in best.items():
        k = by_price[p0]
        if k:
            d = details[k]
            print(f"  {sid:28s} optimum at {p0} NOK/kg: transfer {d['transfer_g'] or '-'} g, "
                  f"harvest {d['harvest_kg']:g} kg, LCOP {d['lcop']:.2f}")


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
