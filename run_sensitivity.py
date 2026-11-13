"""Sensitivity analysis of the economics for every compared cycle (biology unchanged).

Reprices the economic input of each cycle used in the results (results/simulation/runs/cycles/<key>/
economic_input.csv, written by run_all.py) under the factors and scenarios in
config/economics/sensitivity.json: each factor's low and high level one at a time (the tornado),
the combined scenarios, and the switching value of each factor (the value at which an alternative
costs the same as conventional production).

Writes:
  results/simulation/economics/runs/sensitivity.csv            LCOP per cycle, strategy and case (base, <factor>_low/_high, scenarios)
  results/simulation/economics/runs/sensitivity_switching.csv  per cycle, factor and alternative: base gap, slope, switching value
  results/simulation/economics/runs/cost_components.csv        per cycle and strategy: present value of each detailed cost
                                                               component (for the strategy accounts; economics/components.py)

run_results.py turns these into the site-level tables, figures and data in results/simulation/economics/.

    python run_sensitivity.py [--workers N] [--components-only]
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import argparse
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategies
from economics.parameters import load_parameters
from economics.sensitivity import load_spec, run_cycle
from economics.components import detailed
from run_all import PARAMETER_FILES, RUNS, SCENARIOS, complete_cycles, plant

SENSITIVITY = ROOT / "config/economics/sensitivity.json"
ECONOMICS = ROOT / "results/simulation/economics"  # everything from the economic sensitivity analysis
ECONOMICS_RUNS = ECONOMICS / "runs"


def strategies():
    out = [StrategyConfig(**r) for r in json.loads((SCENARIOS / "strategies.json").read_text(encoding="utf-8"))]
    return out + load_staged_strategies(SCENARIOS / "staged.json", out)


def _inputs(row):
    positions = None if pd.isna(row.site_cages) else int(row.site_cages)
    cfg = replace(ModelConfig(), locality_id=int(row.locality_id), site_cages=positions)
    plants = {s.scenario_id: plant(s, cfg) for s in strategies()}
    rows = pd.read_csv(RUNS / "cycles" / row.key / "economic_input.csv")
    return rows, plants, load_parameters(*PARAMETER_FILES), int(row.production_area_code)


def components(row):
    """Detailed cost components (present values) per strategy for one cycle."""
    row = pd.Series(row)
    rows, plants, params, po = _inputs(row)
    return pd.DataFrame([dict(key=row.key, locality_id=int(row.locality_id), scenario_id=sid, **c)
                         for sid, c in detailed(rows, plants, params, po).items()])


def one(row):
    """Cases, switching values and cost components for one cycle (a dict from complete_cycles)."""
    rows, plants, params, po = _inputs(pd.Series(row))
    cases, switching = run_cycle(rows, plants, params, load_spec(SENSITIVITY), po)
    return cases.assign(key=row["key"]), switching.assign(key=row["key"]), components(row)


def write_components(frames):
    (pd.concat(frames, ignore_index=True).sort_values(["key", "scenario_id"], kind="stable")
     .to_csv(ECONOMICS_RUNS / "cost_components.csv", index=False))


def main(workers, components_only=False):
    load_spec(SENSITIVITY)  # fail early on a bad file
    ECONOMICS_RUNS.mkdir(parents=True, exist_ok=True)
    cycles = complete_cycles()
    if components_only:
        with ProcessPoolExecutor(workers) as pool:
            write_components(list(pool.map(components, cycles, chunksize=8)))
        print(f"Cost components for {len(cycles)} cycles")
        return
    cases, switching, parts = [], [], []
    with ProcessPoolExecutor(workers) as pool:
        for i, (c, s, k) in enumerate(pool.map(one, cycles, chunksize=4), 1):
            cases.append(c)
            switching.append(s)
            parts.append(k)
            if i % 100 == 0 or i == len(cycles):
                print(f"{i}/{len(cycles)}", flush=True)
    write_components(parts)
    (pd.concat(cases, ignore_index=True).sort_values(["key", "case_id", "scenario_id"], kind="stable")
     .to_csv(ECONOMICS_RUNS / "sensitivity.csv", index=False))
    (pd.concat(switching, ignore_index=True).sort_values(["key", "factor", "scenario_id"], kind="stable")
     .to_csv(ECONOMICS_RUNS / "sensitivity_switching.csv", index=False))
    print(f"Cycles: {len(cycles)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sensitivity analysis of the economics (biology unchanged).")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--components-only", action="store_true",
                        help="only the detailed cost components for the strategy accounts")
    args = parser.parse_args()
    main(args.workers, args.components_only)
