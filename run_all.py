"""Run every selected production cycle: biology, economics and sensitivity cases.

Reads data/sites/cycles.csv and data/sites/site_weeks.csv (build_site_inputs.py) and the PreventLice
site files (fetch_preventlice.py). Each cycle is run with the four strategies in
config/scenarios/naveide.json and semi_closed_to_open.json, the shared setup in
config/scenarios/naveide_setup.json, and the site's own number of production-unit positions.

Writes:
  outputs/all_cycles/summary.csv       one row per cycle and strategy: biology, LCOP and its items
  outputs/all_cycles/sensitivity.csv   LCOP per cycle, strategy and sensitivity case
  outputs/all_cycles/excluded.csv      cycles that could not be run, and why
  outputs/all_cycles/cycles/<key>/     per-cycle weekly results and economic input (not committed)

    python run_all.py [--workers N] [--limit N]
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from aquaculture_model.validation import detect_cycles
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import compare
from scenarios.economic_input import economic_input
from scenarios.cycle_report import comparison_table
from economics.parameters import load_parameters, value
from economics.cashflows import ledger, evaluate
from economics.sensitivity import load_cases, run_cases
from economics.regulation import unntak_eligibility

SITE_WEEKS = ROOT / "data/sites/site_weeks.csv"
CYCLES = ROOT / "data/sites/cycles.csv"
PREVENTLICE = ROOT / "data/PreventLice"
SCENARIOS = ROOT / "config/scenarios"
PARAMETER_FILES = [ROOT / "config/economics/shared.json", ROOT / "config/economics/technologies.json",
                   ROOT / "config/economics/production_areas.json"]
SENSITIVITY = ROOT / "config/economics/sensitivity.json"
OUT = ROOT / "outputs/all_cycles"
MAX_EXTENSION_WEEKS = 52  # weeks past observed fallowing allowed for every strategy to reach harvest


def load_cycles():
    cycles = pd.read_csv(CYCLES, parse_dates=["stocked", "last_active_week", "observed_fallow_start"])
    cycles["key"] = cycles.locality_id.astype(str) + "_" + cycles.stocked.dt.strftime("%Y-%m-%d")
    return cycles


def model_inputs(row):
    """Configuration, strategies, site weeks, PreventLice profile and cycle number for one cycle."""
    setup = json.loads((SCENARIOS / "naveide_setup.json").read_text(encoding="utf-8"))
    cfg = replace(ModelConfig(), locality_id=int(row.locality_id), **{**setup, "site_cages": int(row.site_cages)},
                  harvest_policy="whole_cohort")
    strategies = [StrategyConfig(**r) for r in json.loads((SCENARIOS / "naveide.json").read_text(encoding="utf-8"))]
    strategies.append(load_staged_strategy(SCENARIOS / "semi_closed_to_open.json", strategies))
    site = load_site_data(SITE_WEEKS, int(row.locality_id))
    profile = pd.read_csv(PREVENTLICE / f"site_{int(row.locality_id)}_raw.csv", parse_dates=["date"])
    cycles = detect_cycles(site)
    cycle_id = int(cycles.loc[cycles.cycle_start.eq(row.stocked), "cycle_id"].iloc[0])
    return cfg, strategies, site, profile, cycle_id


def plant(strategy, cfg):
    if strategy.technology == "staged":
        c = strategy.stage_configs(cfg)
        return [(strategy.nursery.technology, c["nursery"].cages), (strategy.growout.technology, c["growout"].cages)]
    return [(strategy.technology, strategy.model_config(cfg).cages)]


def run_cycle(row):
    """Biology, economics and sensitivity cases for one cycle; returns (summary, sensitivity) frames."""
    row = SimpleNamespace(**row) if isinstance(row, dict) else row
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    summary, weekly, _, _ = compare(site, profile, cfg, strategies, operational=True, cycle_id=cycle_id,
                                    max_extension_weeks=MAX_EXTENSION_WEEKS)
    table = comparison_table(weekly, summary).set_index("scenario_id")
    lice = pd.to_numeric(site.set_index("date")["adult_female_lice"], errors="coerce")
    rows = economic_input(weekly, summary, strategies, cfg, site_lice=lice)
    params = load_parameters(*PARAMETER_FILES)
    po = int(row.production_area_code)
    fallow, red = "fallow_weeks", f"red_area_capacity_cut_share.po{po}"
    plants = {s.scenario_id: plant(s, cfg) for s in strategies}
    results = []
    for s in strategies:
        g = rows.loc[rows.scenario_id.eq(s.scenario_id)]
        book = ledger(g, plants[s.scenario_id], params, value(params, fallow), value(params, red))
        results.append(dict(scenario_id=s.scenario_id, **table.loc[s.scenario_id].to_dict(),
                            **evaluate(book, params), **unntak_eligibility(g)))
    ident = dict(key=row.key, locality_id=int(row.locality_id), locality_name=row.locality_name,
                 production_area_code=po, site_cages=int(row.site_cages), stocked=row.stocked.date(),
                 observed_fallow_start=row.observed_fallow_start.date(),
                 mean_temperature_c=float(weekly.loc[weekly.scenario_id.eq("conventional_matched"), "temperature_c"].mean()))
    out = pd.DataFrame(results).assign(**ident)
    sens = run_cases(rows, plants, params, load_cases(SENSITIVITY, str(po)), str(po),
                     fallow_name=fallow, red_name=red).assign(key=row.key)
    detail = OUT / "cycles" / row.key
    detail.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(detail / "weekly_results.csv", index=False)
    rows.to_csv(detail / "economic_input.csv", index=False)
    return out, sens


def main(workers, limit=None):
    OUT.mkdir(parents=True, exist_ok=True)
    cycles = load_cycles()
    if limit:
        cycles = cycles.head(limit)
    summaries, sensitivities, excluded = [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(run_cycle, row._asdict()): row for row in cycles.itertuples(index=False)}
        for i, job in enumerate(as_completed(jobs), 1):
            row = jobs[job]
            try:
                out, sens = job.result()
                summaries.append(out)
                sensitivities.append(sens)
                if not out.policy_status.eq("harvested").all():
                    excluded.append(dict(key=row.key, reason="not every strategy reached harvest: " + ", ".join(
                        out.loc[out.policy_status.ne("harvested"), "scenario_id"])))
            except Exception as exc:  # recorded, not fatal: the cycle is reported as excluded
                excluded.append(dict(key=row.key, reason=f"{type(exc).__name__}: {exc}"))
            print(f"{i}/{len(cycles)} {row.key}", flush=True)
    if not summaries:
        raise SystemExit("No cycle could be run:\n" + "\n".join(f"{e['key']}: {e['reason']}" for e in excluded))
    summary = pd.concat(summaries, ignore_index=True)
    first = ["key", "locality_id", "locality_name", "production_area_code", "stocked", "scenario_id"]
    summary = summary[first + [c for c in summary.columns if c not in first]].sort_values(["production_area_code", "key", "scenario_id"])
    summary.to_csv(OUT / "summary.csv", index=False)
    pd.concat(sensitivities, ignore_index=True).to_csv(OUT / "sensitivity.csv", index=False)
    pd.DataFrame(excluded, columns=["key", "reason"]).sort_values("key").to_csv(OUT / "excluded.csv", index=False)
    print(f"Cycles run: {summary.key.nunique()} of {len(cycles)}; excluded or incomplete: {len(excluded)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run all selected cycles.")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--limit", type=int, help="run only the first N cycles (testing)")
    args = parser.parse_args()
    main(args.workers, args.limit)
