"""Economic comparison of one completed biology run (no biology is re-run here).

Reads outputs/comparisons/<site>/cycle_<N>/economic_input.csv and its run_manifest.json,
prices the quantities with config/economics/*.json and writes .../cycle_<N>/economics/.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model.outputs import COMPARISONS
from economics.parameters import load_parameters, missing, value
from economics.cashflows import infrastructure, ledger, evaluate
from economics.report import parameter_register, cost_figure, write_report, sensitivity_figure
from economics.sensitivity import load_cases, run_cases
from economics.regulation import unntak_eligibility

PARAMETER_FILES = [ROOT / "config/economics/shared.json", ROOT / "config/economics/technologies.json",
                   ROOT / "config/economics/sites.json"]
SENSITIVITY = ROOT / "config/economics/sensitivity.json"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(site, cycle_id):
    biology = ROOT / COMPARISONS / site / f"cycle_{cycle_id}"
    manifest_path = biology / "run_manifest.json"
    source = biology / "economic_input.csv"
    if not manifest_path.is_file() or not source.is_file():
        raise SystemExit(f"No biology run at {biology}; run run_harvest_comparison.py --site {site} --cycle {cycle_id} first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") != "complete":
        raise SystemExit(f"Biology run status is '{manifest.get('status')}', not complete")
    params = load_parameters(*PARAMETER_FILES)
    # Other sites' parameters may still be missing; only this site's are required.
    gaps = [n for n in missing(params) if not n.startswith("sites.") or n.startswith(f"sites.{site}.")]
    if gaps:
        raise SystemExit("Missing economic parameters (fill config/economics/*.json):\n  " + "\n  ".join(gaps))
    output = biology / "economics"
    (output / "details").mkdir(parents=True, exist_ok=True)
    rows = pd.read_csv(source, parse_dates=["date", "state_date"])
    plant = infrastructure(manifest)
    fallow_weeks = value(params, f"sites.{site}.fallow_weeks")
    # Red-area capacity usable only in qualifying closed units (t).
    protected_t = (value(params, f"sites.{site}.red_area_capacity_cut_share")
                   * manifest["biological_config"]["site_mab_kg"] / 1000)
    results, ledgers = [], []
    for scenario_id, g in rows.groupby("scenario_id", sort=False):
        book = ledger(g, plant[scenario_id], params, fallow_weeks, protected_t)
        results.append(dict(scenario_id=scenario_id, **evaluate(book, params), **unntak_eligibility(g)))
        ledgers.append(book.assign(scenario_id=scenario_id))
    summary = pd.DataFrame(results)
    register = parameter_register(params)
    summary.to_csv(output / "cost_summary.csv", index=False)
    register.to_csv(output / "parameters.csv", index=False)
    pd.concat(ledgers, ignore_index=True).to_csv(output / "details/weekly_cashflows.csv", index=False)
    title = f"{manifest['site']['name']}, cycle {cycle_id}"
    prices = value(params, "price_scenarios_nok_per_kg_gutted")
    cost_figure(summary, prices, title, output / "cost_breakdown.png")
    sensitivity = run_cases(rows, plant, params, load_cases(SENSITIVITY, site), site, protected_t)
    sensitivity.to_csv(output / "sensitivity.csv", index=False)
    sensitivity_figure(sensitivity, title, output / "sensitivity.png")
    write_report(summary, register,
                 f"Reproduce: `python run_economic_comparison.py --site {site} --cycle {cycle_id}`.", title, output,
                 sensitivity=sensitivity)
    (output / "run_manifest.json").write_text(json.dumps(dict(
        status="complete", finished_utc=datetime.now(timezone.utc).isoformat(), site=site, cycle_id=cycle_id,
        biology_manifest_sha256=sha256(manifest_path), economic_input_sha256=sha256(source),
        parameter_sha256={p.name: sha256(p) for p in [*PARAMETER_FILES, SENSITIVITY]},
        code_sha256={str(p.relative_to(ROOT)): sha256(p) for p in [Path(__file__), *sorted((ROOT / "src/economics").glob("*.py"))]},
    ), indent=2) + "\n", encoding="utf-8")
    print(summary[["scenario_id", "status", "cycle_weeks", "gutted_t_per_year", "lcop_nok_per_kg_gutted"]].to_string(index=False))
    print(f"Results: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Price a completed biology run.")
    parser.add_argument("--site", default="naveide")
    parser.add_argument("--cycle", type=int, default=5)
    args = parser.parse_args()
    main(args.site, args.cycle)
