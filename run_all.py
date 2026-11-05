"""Run every selected production cycle: biology, economics and sensitivity cases.

Reads data/sites/cycles.csv and data/sites/site_weeks.csv (build_site_inputs.py) and the PreventLice
site files (fetch_preventlice.py). Each cycle is run with the seven strategies in
config/scenarios/strategies.json and staged.json, the shared setup in ModelConfig, and the
site's own number of production-unit positions (the denominator of reported treatment coverage).

Writes:
  results/simulation/runs/summary.csv       one row per cycle and strategy: biology, LCOP and its items
  results/simulation/runs/sensitivity.csv   LCOP per cycle, strategy and sensitivity case
  results/simulation/runs/excluded.csv      cycles that could not be run, and why
  results/simulation/runs/implausible.csv   run, but not used: conventional harvest > PLAUSIBLE_EXTENSION_WEEKS past fallowing
  results/simulation/runs/cycles/<key>/     per-cycle weekly results and economic input (not committed)

    python run_all.py [--workers N] [--limit N]
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path
import argparse
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from aquaculture_model.cycles import detect_cycles
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategies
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
RUNS = ROOT / "results/simulation/runs"
EXAMPLE_CYCLE = "11611_2022-09-05"  # Naveide, the case site: the cycle in the accounts table and the break-even example
# Cycles shown week by week (figure name: cycle key); the second is a site in production area 6 with many treatments
EXAMPLE_CYCLES = {"example_cycle": EXAMPLE_CYCLE, "example_cycle_2": "29116_2022-04-04"}
MAX_EXTENSION_WEEKS = 26  # run horizon: weeks past observed fallowing allowed for every strategy to reach harvest (was 52)
# Plausibility criterion (decision 2026-11-05): a cycle is used only if the conventional cohort reaches harvest
# within this many weeks of the observed fallowing. A site is harvested over several weeks, so a longer gap
# means the observed cohort started from a different smolt size or ended for reasons outside the model.
PLAUSIBLE_EXTENSION_WEEKS = 10


def load_cycles():
    cycles = pd.read_csv(CYCLES, parse_dates=["stocked", "last_active_week", "observed_fallow_start"])
    cycles["key"] = cycles.locality_id.astype(str) + "_" + cycles.stocked.dt.strftime("%Y-%m-%d")
    return cycles


def complete_cycles():
    """Cycles used in the results, as dicts: every strategy reached harvest in run_all (not in
    excluded.csv) and the conventional cohort harvested within PLAUSIBLE_EXTENSION_WEEKS of the
    observed fallowing (the plausibility criterion; the dropped cycles are listed in implausible.csv)."""
    excluded = set(pd.read_csv(RUNS / "excluded.csv").key)
    summary = pd.read_csv(RUNS / "summary.csv", usecols=["key", "scenario_id", "weeks_after_observed_fallowing"])
    conventional = summary[summary.scenario_id.eq("conventional")].set_index("key").weeks_after_observed_fallowing
    implausible = set(conventional.index[conventional > PLAUSIBLE_EXTENSION_WEEKS])
    return [r._asdict() for r in load_cycles().itertuples(index=False)
            if r.key not in excluded and r.key not in implausible]


def model_inputs(row):
    """Configuration, strategies, site weeks, PreventLice profile and cycle number for one cycle."""
    positions = None if pd.isna(row.site_cages) else int(row.site_cages)
    cfg = replace(ModelConfig(), locality_id=int(row.locality_id), site_cages=positions)
    strategies = [StrategyConfig(**r) for r in json.loads((SCENARIOS / "strategies.json").read_text(encoding="utf-8"))]
    strategies += load_staged_strategies(SCENARIOS / "staged.json", strategies)
    site = load_site_data(SITE_WEEKS, int(row.locality_id))
    profile = pd.read_csv(PREVENTLICE / f"site_{int(row.locality_id)}_raw.csv", parse_dates=["date"])
    cycles = detect_cycles(site)
    cycle_id = int(cycles.loc[cycles.cycle_start.eq(row.stocked), "cycle_id"].iloc[0])
    return cfg, strategies, site, profile, cycle_id


def plant(strategy, cfg):
    """[(technology, units)] the cohort occupies: positions of open or submerged cages, semi-closed units."""
    if strategy.technology == "staged":
        c = strategy.stage_configs(cfg)
        return [(strategy.nursery.technology, c["nursery"].cages), (strategy.growout.technology, c["growout"].cages)]
    return [(strategy.technology, strategy.model_config(cfg).cages)]


def costs(rows, strategy, cfg, params, po):
    """LCOP, its items and EAV for one strategy's economic input rows (production area po)."""
    book = ledger(rows.loc[rows.scenario_id.eq(strategy.scenario_id)], plant(strategy, cfg), params,
                  value(params, "fallow_weeks"), value(params, f"red_area_capacity_cut_share.po{po}"))
    return evaluate(book, params)


def simulate(inputs, params, po, schedule=None):
    """Biology and costs per strategy for one cycle, with the treatment records set by `schedule`."""
    cfg, strategies, site, profile, cycle_id = inputs
    summary, weekly = compare(site, profile, cfg, strategies, cycle_id=cycle_id,
                                    max_extension_weeks=MAX_EXTENSION_WEEKS, schedule=schedule)
    rows = economic_input(weekly, summary, strategies)
    status = summary.set_index("scenario_id").policy_status
    result = pd.DataFrame([dict(scenario_id=s.scenario_id, policy_status=status[s.scenario_id],
                                treatment_weeks=int(weekly.loc[weekly.scenario_id.eq(s.scenario_id)].treatment_count.gt(0).sum()),
                                **costs(rows, s, cfg, params, po)) for s in strategies])
    return result, weekly


def run_cycle(row):
    """Biology, economics and sensitivity cases for one cycle; returns (summary, sensitivity) frames."""
    row = pd.Series(row)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    summary, weekly = compare(site, profile, cfg, strategies, cycle_id=cycle_id,
                                    max_extension_weeks=MAX_EXTENSION_WEEKS)
    table = comparison_table(weekly, summary).set_index("scenario_id")
    lice = pd.to_numeric(site.set_index("date")["adult_female_lice"], errors="coerce")
    rows = economic_input(weekly, summary, strategies, site_lice=lice)
    params = load_parameters(*PARAMETER_FILES)
    po = int(row.production_area_code)
    plants = {s.scenario_id: plant(s, cfg) for s in strategies}
    results = [dict(scenario_id=s.scenario_id, **table.loc[s.scenario_id].to_dict(), **costs(rows, s, cfg, params, po),
                    **unntak_eligibility(rows.loc[rows.scenario_id.eq(s.scenario_id)])) for s in strategies]
    ident = dict(key=row.key, locality_id=int(row.locality_id), locality_name=row.locality_name,
                 production_area_code=po, site_cages=row.site_cages, site_cages_source=row.site_cages_source, stocked=pd.Timestamp(row.stocked).date(),
                 observed_fallow_start=pd.Timestamp(row.observed_fallow_start).date(),
                 mean_temperature_c=float(weekly.loc[weekly.scenario_id.eq("conventional"), "temperature_c"].mean()))
    out = pd.DataFrame(results).assign(**ident)
    sens = run_cases(rows, plants, params, load_cases(SENSITIVITY), po).assign(key=row.key)
    detail = RUNS / "cycles" / row.key
    detail.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(detail / "weekly_results.csv", index=False)
    rows.to_csv(detail / "economic_input.csv", index=False)
    return out, sens


def main(workers, limit=None):
    RUNS.mkdir(parents=True, exist_ok=True)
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
                    failed = out.loc[out.policy_status.ne("harvested")]
                    excluded.append(dict(key=row.key, reason="not every strategy reached harvest: " + ", ".join(
                        f"{f.scenario_id} ({f.policy_status})" for f in failed.itertuples())))
            except Exception as exc:  # recorded, not fatal: the cycle is reported as excluded
                excluded.append(dict(key=row.key, reason=f"{type(exc).__name__}: {exc}"))
            print(f"{i}/{len(cycles)} {row.key}", flush=True)
    if not summaries:
        raise SystemExit("No cycle could be run:\n" + "\n".join(f"{e['key']}: {e['reason']}" for e in excluded))
    summary = pd.concat(summaries, ignore_index=True)
    first = ["key", "locality_id", "locality_name", "production_area_code", "stocked", "scenario_id"]
    summary = summary[first + [c for c in summary.columns if c not in first]].sort_values(["production_area_code", "key", "scenario_id"])
    summary.to_csv(RUNS / "summary.csv", index=False)
    (pd.concat(sensitivities, ignore_index=True).sort_values(["key", "case_id", "scenario_id"], kind="stable")
     .to_csv(RUNS / "sensitivity.csv", index=False))
    pd.DataFrame(excluded, columns=["key", "reason"]).sort_values("key").to_csv(RUNS / "excluded.csv", index=False)
    print(f"Cycles run: {summary.key.nunique()} of {len(cycles)}; excluded or incomplete: {len(excluded)}")
    conv = summary[summary.scenario_id.eq("conventional")]
    implausible = conv.loc[conv.weeks_after_observed_fallowing > PLAUSIBLE_EXTENSION_WEEKS,
                           ["key", "weeks_after_observed_fallowing"]].sort_values("key")
    implausible.to_csv(RUNS / "implausible.csv", index=False)
    print(f"Conventional harvest more than {PLAUSIBLE_EXTENSION_WEEKS} weeks past observed fallowing (not used): "
          f"{len(implausible)}; cycles used: {len(complete_cycles())}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run all selected cycles.")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int, help="run only the first N cycles (testing)")
    args = parser.parse_args()
    main(args.workers, args.limit)
