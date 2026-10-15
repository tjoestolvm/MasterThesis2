"""Interactive economic report for every completed site/cycle run (no model is re-run here).

Reads, for each outputs/comparisons/<site>/cycle_<N>/ that has both a complete biology
run and an economics run:
  details/weekly_results.csv          weight and biomass per strategy and week
  comparison_summary.csv              harvest dates and outcomes
  economics/details/weekly_cashflows.csv  weekly costs by category (one repeating cycle)
  economics/cost_summary.csv          LCOP, present values and cycle length
and writes one self-contained page, outputs/economics/economic_report.html, with filters
for location (site and cycle) and salmon price.

Nominal totals are the undiscounted sums of the weekly ledger over one cycle (stocking,
production and fallow). Revenue = price x kg gutted. LCOP and EAV are the discounted
metrics from run_economic_comparison.py; EAV is recomputed in the page for any price.
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model.outputs import COMPARISONS
from economics.cashflows import CATEGORIES
from economics.parameters import load_parameters, value

OUT = ROOT / "outputs/economics/economic_report.html"
PARAMETER_FILES = [ROOT / "config/economics/shared.json", ROOT / "config/economics/technologies.json",
                   ROOT / "config/economics/sites.json"]

# scenario_id: (Norwegian label, colour, dashed). Drawing and table order is the dict order.
STRATEGIES = {
    "conventional_matched": ("Åpen merd", "#2b2b29", False),
    "submerged": ("Nedsenkbar merd", "#2a78d6", False),
    "semi_closed": ("Semi-lukket", "#1baf7a", False),
    "semi_closed_to_open_700g": ("Semi-lukket → åpen (700 g)", "#f4a261", True),
    "semi_closed_to_open": ("Semi-lukket → åpen (1 000 g)", "#eb6834", True),
    "semi_closed_to_open_1500g": ("Semi-lukket → åpen (1 500 g)", "#c2410c", True),
    "semi_closed_to_open_2000g": ("Semi-lukket → åpen (2 000 g)", "#7c2d12", True),
    "semi_closed_to_submerged_700g": ("Semi-lukket → nedsenkbar (700 g)", "#b39ddb", True),
    "semi_closed_to_submerged": ("Semi-lukket → nedsenkbar (1 000 g)", "#8b5cf6", True),
    "semi_closed_to_submerged_1500g": ("Semi-lukket → nedsenkbar (1 500 g)", "#6d28d9", True),
    "semi_closed_to_submerged_2000g": ("Semi-lukket → nedsenkbar (2 000 g)", "#3b0764", True),
}
COST_LABELS = {
    "smolts": "Smolt", "feed": "Fôr", "treatments": "Lusebehandling", "harvest": "Slakt og frakt",
    "other_operating": "Annen drift og forsikring", "labour": "Lønn",
    "infrastructure_capital": "Kapitalkostnad (annuitet)",
    "infrastructure_operation": "Vedlikehold og energi", "licence": "Lisens (MTB)",
    "transfer": "Overføring (fase 1 → 2)",
}
assert set(COST_LABELS) == set(CATEGORIES)


def num(x, digits=3):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) or pd.isna(x) else round(float(x), digits)


def run_data(site, entry, run, params):
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    weekly = pd.read_csv(run / "details/weekly_results.csv", parse_dates=["date", "state_date"])
    summary = pd.read_csv(run / "comparison_summary.csv", parse_dates=["first_harvest_date", "final_harvest_date"])
    ledger = pd.read_csv(run / "economics/details/weekly_cashflows.csv")
    costs = pd.read_csv(run / "economics/cost_summary.csv").set_index("scenario_id")
    bio = manifest["biological_config"]
    cycle = manifest["selected_cycle_id"]
    stocked = weekly.date.min()
    strategies = []
    for sid, (label, color, dashed) in STRATEGIES.items():
        g = weekly.loc[weekly.scenario_id.eq(sid)].sort_values("date")
        if g.empty:
            continue
        s = summary.set_index("scenario_id").loc[sid]
        book = ledger.loc[ledger.scenario_id.eq(sid)].sort_values("time_weeks")
        c = costs.loc[sid]
        stage = g["stage"].fillna("full_cycle") if "stage" in g else pd.Series("full_cycle", index=g.index)
        transfer = g.loc[g.get("transfer_occurred", pd.Series(False, index=g.index)).eq(True), "state_date"]
        totals = {k: float(book[k].sum()) for k in CATEGORIES}
        cumulative = book[CATEGORIES].sum(axis=1).cumsum()
        strategies.append(dict(
            id=sid, label=label, color=color, dashed=dashed,
            status=s.policy_status, harvested=bool(s.policy_status == "harvested"),
            # Weekly states; the first point is the stocked state.
            dates=[stocked.strftime("%Y-%m-%d"), *g.state_date.dt.strftime("%Y-%m-%d")],
            weight_kg=[num(bio["initial_weight_g"] / 1000), *(num(v / 1000) for v in g.weight_end_g)],
            biomass_t=[num(bio["initial_fish"] * bio["initial_weight_g"] / 1e6, 1),
                       *(num(v / 1000, 1) for v in g.biomass_end_kg)],
            harvest_date=s.final_harvest_date.strftime("%Y-%m-%d") if pd.notna(s.final_harvest_date) else None,
            harvest_weight_kg=num(s.mean_harvest_weight_kg),
            transfer_date=transfer.iloc[0].strftime("%Y-%m-%d") if len(transfer) else None,
            # Weeks in each phase of production, then fallow.
            nursery_weeks=int(stage.eq("nursery").sum()), growout_weeks=int(stage.eq("growout").sum()),
            production_weeks=len(g), fallow_weeks=int(book.phase.eq("fallow").sum()),
            harvested_fish=num(s.harvested_fish, 0), harvested_live_t=num(s.harvested_live_biomass_t, 1),
            survival_percent=num(s.harvested_percent, 2),
            gutted_kg=float(book.gutted_kg.sum()),
            costs=totals, total_cost=sum(totals.values()),
            # Ledger weeks from stocking (0) through fallow; cumulative nominal cost.
            ledger_weeks=[int(t) for t in book.time_weeks], cumulative_cost=[num(v, 0) for v in cumulative],
            lcop=num(c.lcop_nok_per_kg_gutted), pv_cost=num(c.pv_cost_nok, 0), pv_gutted_kg=num(c.pv_gutted_kg, 0),
            eav_cycle_weeks=int(c.cycle_weeks),
        ))
    return dict(key=f"{site}-{cycle}", site=site, name=entry["name"], locality_id=entry["locality_id"],
                cycle=cycle, stocked=stocked.strftime("%Y-%m-%d"),
                mab_t=bio["site_mab_kg"] / 1000, harvest_target_kg=bio["harvest_weight_g"] / 1000,
                initial_fish=bio["initial_fish"], fallow_weeks=value(params, f"sites.{site}.fallow_weeks"),
                strategies=strategies)


def collect():
    params = load_parameters(*PARAMETER_FILES)
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    runs, skipped = [], []
    for site, entry in sites.items():
        cycles = sorted((ROOT / COMPARISONS / site).glob("cycle_*"), key=lambda p: int(p.name.split("_")[1]))
        for run in cycles:
            manifest = run / "run_manifest.json"
            if not (manifest.is_file() and (run / "economics/cost_summary.csv").is_file()):
                skipped.append(f"{site}/{run.name}: no economics run")
                continue
            if json.loads(manifest.read_text(encoding="utf-8")).get("status") != "complete":
                skipped.append(f"{site}/{run.name}: biology run not complete")
                continue
            runs.append(run_data(site, entry, run, params))
    meta = dict(prices=value(params, "price_scenarios_nok_per_kg_gutted"),
                discount_rate=value(params, "discount_rate_real_annual"),
                yield_factor=value(params, "live_to_gutted_yield"),
                cost_labels=COST_LABELS, generated=pd.Timestamp.now().strftime("%d.%m.%Y %H:%M"))
    return runs, meta, skipped


def main():
    runs, meta, skipped = collect()
    if not runs:
        raise SystemExit("No completed biology + economics runs found under outputs/comparisons/")
    template = (ROOT / "src/economics/report_template.html").read_text(encoding="utf-8")
    payload = json.dumps(dict(runs=runs, meta=meta), ensure_ascii=False, separators=(",", ":"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(template.replace("/*__DATA__*/null", payload.replace("</", "<\\/")), encoding="utf-8")
    for r in runs:
        print(f"{r['name']}, syklus {r['cycle']}: {len(r['strategies'])} strategier")
    for s in skipped:
        print("Skipped", s)
    print(f"Report: {OUT}")


if __name__ == "__main__":
    main()
