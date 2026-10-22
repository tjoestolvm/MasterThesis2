"""Optimal rule against fixed rules, per strategy (no model is re-run here).

Reads outputs/optimisation/<site>/cycle_<N>/report_data.json (written by run_optimisation.py)
and writes outputs/economics/rule_comparison_report.html, with filters for location (site
and cycle), strategy and salmon price (default 115 NOK/kg gutted). For the chosen strategy it
compares the EAV-optimal rule with fixed rules decided in advance:

- one technology (open, submerged, semi-closed): every harvest weight on the grid,
  3.0-5.5 kg in steps of 0.25 kg;
- two phases (semi-closed -> open or submerged): Aksel's rules from Kombo, transfer at
  700, 1,000, 1,500 or 2,000 g and harvest at 5 kg.

The page shows the full key-figure accounts per rule, the EAV of every rule, weight over
time and the lice treatments each rule receives. Costs are at base values (no sliders).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import run_economic_report as base
from optimisation.policy_grid import key as rule_key

OUT = ROOT / "outputs/economics/rule_comparison_report.html"
TEMPLATE = ROOT / "src/economics/rule_comparison_template.html"
DEFAULT_PRICE = 115
# Aksel's two-phase rules in Kombo (config/scenarios/semi_closed_to_*_<t>g.json): transfer at
# these weights, harvest of the whole cohort at the shared 5 kg rule.
AKSEL_TRANSFERS_G = [700, 1000, 1500, 2000]
AKSEL_HARVEST_KG = 5.0
GRID_FIELDS = ["key", "strategy", "transfer_g", "harvest_kg", "admissible", "status", "pv_cost", "pv_kg", "cycle_weeks", "lcop"]
RUN_FIELDS = ["key", "site", "name", "locality_id", "cycle", "stocked", "observed_fallow", "mab_t", "initial_fish",
              "initial_weight_g", "fallow_weeks", "harvest_weights_kg", "transfer_weights_g", "prices", "staged",
              "optimum", "treatment_rules"]


def load_runs():
    """Completed runs with the observed treatments (user treatment-plan scenarios are left out)."""
    runs = []
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    for site in sites:
        for folder in sorted((base.RUNS / site).glob("cycle_*"), key=lambda p: p.name):
            if not folder.name.split("_")[1].isdigit() or len(folder.name.split("_")) != 2:
                continue
            manifest, data = folder / "run_manifest.json", folder / "report_data.json"
            if not (manifest.is_file() and data.is_file()):
                continue
            if json.loads(manifest.read_text(encoding="utf-8")).get("status") != "complete":
                continue
            runs.append(slim(json.loads(data.read_text(encoding="utf-8"))))
    runs.sort(key=lambda r: (list(sites).index(r["site"]), r["cycle"]))
    return runs


def slim(run):
    """Keep the grid summary for every rule, and full details only for the rules compared."""
    keys = {g["key"] for g in run["grid"]}
    compared = {}
    for sid, staged in run["staged"].items():
        if staged:
            fixed = [rule_key(sid, t, AKSEL_HARVEST_KG) for t in AKSEL_TRANSFERS_G]
            missing = [k for k in fixed if k not in keys]
            if missing:
                raise ValueError(f"{run['key']}: Aksel's rules not on the grid: {missing}")
            compared[sid] = fixed
        else:
            compared[sid] = [g["key"] for g in run["grid"] if g["strategy"] == sid]
    keep = {k for ks in compared.values() for k in ks} | {k for o in run["optimum"].values() for k in o.values() if k}
    out = {f: run[f] for f in RUN_FIELDS}
    out.update(grid=[{f: g.get(f) for f in GRID_FIELDS} for g in run["grid"]],
               details={k: v for k, v in run["details"].items() if k in keep},
               fixed=compared, default_price=DEFAULT_PRICE if DEFAULT_PRICE in run["prices"] else run["default_price"])
    return out


def main():
    runs = load_runs()
    if not runs:
        raise SystemExit("No completed optimisation runs; run run_optimisation.py first")
    meta = base.build_meta()
    meta.update(aksel_transfers_g=AKSEL_TRANSFERS_G, aksel_harvest_kg=AKSEL_HARVEST_KG)
    payload = json.dumps(dict(runs=runs, meta=meta), ensure_ascii=False, separators=(",", ":"))
    style = base.TEMPLATE.read_text(encoding="utf-8").split("<style>", 1)[1].split("</style>", 1)[0]
    html = (TEMPLATE.read_text(encoding="utf-8").replace("/*__STYLE__*/", style)
            .replace("/*__DATA__*/null", payload.replace("</", "<\\/")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    for r in runs:
        print(f"{r['name']}, syklus {r['cycle']}: {len(r['details'])} regler med detaljer")
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
