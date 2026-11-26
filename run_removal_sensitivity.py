"""Sensitivity of the submerged result to the treatment-removal rule (biology rerun).

Submerged keeps a share s = R^beta of the lice treatment weeks, where R is the lice exposure
at 15-30 m relative to 1-15 m (base beta = 0.5). This reruns conventional and the strategies
with submerged cages (full cycle and grow-out after a semi-closed nursery) for each complete
cycle in results/simulation/runs with beta = 0.25 (more treatments kept), 0.5 and 1 (fewer kept),
and prices them with the base economic parameters.

Writes results/simulation/runs/removal_rule.csv (per cycle and beta) and removal_rule_summary.csv.

    python run_removal_sensitivity.py [--workers N]
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.parameters import load_parameters
from run_all import PARAMETER_FILES, RUNS, complete_cycles, model_inputs, simulate

BETAS = [0.25, 0.5, 1.0]


def with_beta(strategy, beta):
    """The strategy with its submerged cages keeping R**beta of the treatment weeks."""
    if strategy.technology == "staged":
        return replace(strategy, growout=replace(strategy.growout, lice_exposure_power=beta))
    return replace(strategy, lice_exposure_power=beta)


def uses_submerged(strategy):
    """Whether the strategy holds the fish in submerged cages (full cycle or grow-out)."""
    return "submerged" in (strategy.technology, getattr(strategy, "growout", strategy).technology)


def cycle(row):
    """Conventional and the submerged strategies of one cycle at every beta."""
    row = pd.Series(row)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    params, po = load_parameters(*PARAMETER_FILES), int(row.production_area_code)
    conventional = [s for s in strategies if s.scenario_id == "conventional"]
    out = []
    for beta in BETAS:
        run = conventional + [with_beta(s, beta) for s in strategies if uses_submerged(s)]
        result, _ = simulate((cfg, run, site, profile, cycle_id), params, po)
        out.append(result.assign(key=row.key, beta=beta))
    return pd.concat(out, ignore_index=True)


def main(workers):
    with ProcessPoolExecutor(workers) as pool:
        out = pd.concat(pool.map(cycle, complete_cycles()), ignore_index=True)
    out.to_csv(RUNS / "removal_rule.csv", index=False)
    lcop = out.pivot_table(index=["key", "beta"], columns="scenario_id", values="lcop_nok_per_kg_round")
    gap = lcop.drop(columns="conventional").sub(lcop["conventional"], axis=0).stack().rename("gap").reset_index()
    by = gap.groupby(["scenario_id", "beta"]).gap
    summary = pd.DataFrame({"median_gap": by.median(), "p10_gap": by.quantile(.1), "p90_gap": by.quantile(.9),
                            "share_cheaper": by.apply(lambda g: (g < 0).mean())}).round(3)
    summary.to_csv(RUNS / "removal_rule_summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Submerged removal-rule sensitivity.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
