"""Stochastic partial budget against open net pens, as one page (no model is re-run here).

Reads outputs/optimisation/<site>/cycle_<N>/partial_budget.json (written by run_monte_carlo.py,
which run_optimisation.py calls) and writes outputs/economics/partial_budget_report.html:
for every strategy the change in EAV against open net pens at the same site and cycle,
split into budget items, its distribution under cost uncertainty, which cost factors drive
it (tornado) and how much each factor can change before the advantage disappears.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import run_economic_report as base

OUT = ROOT / "outputs/economics/partial_budget_report.html"
TEMPLATE = ROOT / "src/economics/partial_budget_template.html"
# Source class of each cost factor, which sets its range in config/optimisation.json.
SOURCE = {"feed": "Fiskeridirektoratet", "smolts": "Fiskeridirektoratet", "harvest": "Fiskeridirektoratet",
          "other_operating": "Fiskeridirektoratet", "labour": "Fiskeridirektoratet",
          "licence": "Regjeringen (0 i denne versjonen)",
          "capex_conventional": "Capex", "capex_submerged": "Capex", "capex_semi_closed": "Capex", "capex_site": "Capex",
          "treatments": "Antakelse", "transfer": "Antakelse", "maintenance_energy": "Antakelse"}
RUN_FIELDS = ["key", "site", "name", "locality_id", "cycle", "stocked", "observed_fallow", "initial_fish", "mab_t"]


def load_runs():
    runs = []
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    for site in sites:
        for folder in sorted((base.RUNS / site).glob("cycle_*"), key=lambda p: p.name):
            parts = folder.name.split("_")
            if len(parts) != 2 or not parts[1].isdigit():
                continue  # user treatment-plan scenarios are left out
            budget, data, manifest = (folder / f for f in ("partial_budget.json", "report_data.json", "run_manifest.json"))
            if not (budget.is_file() and data.is_file() and manifest.is_file()):
                continue
            if json.loads(manifest.read_text(encoding="utf-8")).get("status") != "complete":
                continue
            d = json.loads(data.read_text(encoding="utf-8"))
            run = {f: d[f] for f in RUN_FIELDS}
            run["budget"] = json.loads(budget.read_text(encoding="utf-8"))
            runs.append(run)
    runs.sort(key=lambda r: (list(sites).index(r["site"]), r["cycle"]))
    return runs


def main():
    runs = load_runs()
    if not runs:
        raise SystemExit("No partial_budget.json found; run run_monte_carlo.py (or run_optimisation.py) first")
    settings = runs[0]["budget"]["settings"]
    meta = base.build_meta()
    meta = dict(strategies=meta["strategies"], cost_labels=meta["cost_labels"], factor_labels=meta["factor_labels"],
                generated=meta["generated"], source=SOURCE, settings=settings,
                prices=sorted(int(p) for p in runs[0]["budget"]["summary"]),
                default_price=settings["default_price_nok_per_kg_gutted"])
    payload = json.dumps(dict(runs=runs, meta=meta), ensure_ascii=False, separators=(",", ":"))
    style = base.TEMPLATE.read_text(encoding="utf-8").split("<style>", 1)[1].split("</style>", 1)[0]
    html = (TEMPLATE.read_text(encoding="utf-8").replace("/*__STYLE__*/", style)
            .replace("/*__DATA__*/null", payload.replace("</", "<\\/")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    p = str(meta["default_price"])
    for r in runs:
        s = r["budget"]["summary"][p] or {}
        print(f"{r['name']}, syklus {r['cycle']}: " + ", ".join(
            f"{sid} P={v['p_better']:.0%}" for sid, v in s.items() if v))
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
