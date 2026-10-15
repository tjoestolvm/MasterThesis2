"""Interactive report of the EAV-optimal harvest and transfer rules (no model is re-run here).

Reads outputs/optimisation/<site>/cycle_<N>/report_data.json (written by
run_optimisation.py) and writes one self-contained page,
outputs/economics/economic_report.html, with filters for location (site and cycle) and
salmon price. For each price on the price grid the page shows, per strategy, the rule
with the highest EAV, the EAV landscape over all rules, and the weekly biology, costs,
FCR and phase times of the optimal rule.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.cashflows import CATEGORIES
from economics.parameters import load_parameters, value
from optimisation.policy_grid import PARAMETER_FILES

RUNS = ROOT / "outputs/optimisation"
OUT = ROOT / "outputs/economics/economic_report.html"
TEMPLATE = ROOT / "src/economics/report_template.html"

# scenario_id: (Norwegian label, colour, dashed); table and drawing order is the dict order.
STRATEGIES = {
    "conventional_matched": ("Åpen merd", "#2b2b29", False),
    "submerged": ("Nedsenkbar merd", "#2a78d6", False),
    "semi_closed": ("Semi-lukket", "#1baf7a", False),
    "semi_closed_to_open": ("Semi-lukket → åpen", "#eb6834", True),
    "semi_closed_to_submerged": ("Semi-lukket → nedsenkbar", "#8b5cf6", True),
}
COST_LABELS = {
    "smolts": "Smolt", "feed": "Fôr", "treatments": "Lusebehandling", "harvest": "Slakt og frakt",
    "other_operating": "Annen drift og forsikring", "labour": "Lønn",
    "infrastructure_capital": "Kapitalkostnad (annuitet)",
    "infrastructure_operation": "Vedlikehold og energi", "licence": "Lisens (MTB)",
    "transfer": "Overføring (fase 1 → 2)",
}
assert set(COST_LABELS) == set(CATEGORIES)


def collect():
    runs, skipped = [], []
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    for site in sites:
        for folder in sorted((RUNS / site).glob("cycle_*"), key=lambda p: int(p.name.split("_")[1])):
            manifest = folder / "run_manifest.json"
            data = folder / "report_data.json"
            if not (manifest.is_file() and data.is_file()):
                skipped.append(f"{site}/{folder.name}: no optimisation output")
                continue
            if json.loads(manifest.read_text(encoding="utf-8")).get("status") != "complete":
                skipped.append(f"{site}/{folder.name}: optimisation not complete")
                continue
            runs.append(json.loads(data.read_text(encoding="utf-8")))
    return runs, skipped


def main():
    runs, skipped = collect()
    if not runs:
        raise SystemExit("No completed optimisation runs; run run_optimisation.py first")
    meta = dict(strategies=[dict(id=k, label=v[0], color=v[1], dashed=v[2]) for k, v in STRATEGIES.items()],
                cost_labels=COST_LABELS,
                yield_factor=value(load_parameters(*(ROOT / f for f in PARAMETER_FILES)), "live_to_gutted_yield"),
                generated=pd.Timestamp.now().strftime("%d.%m.%Y %H:%M"))
    payload = json.dumps(dict(runs=runs, meta=meta), ensure_ascii=False, separators=(",", ":"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload.replace("</", "<\\/"))
    OUT.write_text(html, encoding="utf-8")
    for r in runs:
        print(f"{r['name']}, syklus {r['cycle']}: {len(r['grid'])} regler")
    for s in skipped:
        print("Skipped", s)
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
