"""Sensitivity of the submerged result to the treatment-removal rule (biology rerun).

Submerged keeps a share s = R^beta of the lice treatment weeks, where R is the lice exposure
at 15-30 m relative to 1-15 m (base beta = 0.5). This reruns conventional and the strategies
with submerged cages (full cycle and grow-out after a semi-closed nursery) for each complete
cycle in outputs/all_cycles with beta = 0.25 (more treatments kept), 0.5 and 1 (fewer kept),
and prices them with the base economic parameters.

Writes outputs/sensitivity/removal_rule.csv (per cycle and beta) and removal_rule_summary.csv.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from production_strategies.staged import StagedStrategyConfig
from scenarios.runner import compare
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value
from economics.cashflows import ledger, evaluate
from run_all import PARAMETER_FILES, MAX_EXTENSION_WEEKS, load_cycles, model_inputs, plant

BETAS = [0.25, 0.5, 1.0]
OUT = ROOT / "outputs/sensitivity"


def with_beta(strategy, beta):
    """The strategy with its submerged cages keeping R**beta of the treatment weeks."""
    if isinstance(strategy, StagedStrategyConfig):
        return replace(strategy, growout=replace(strategy.growout, lice_exposure_power=beta))
    return replace(strategy, lice_exposure_power=beta)


def cycle(row):
    row = pd.Series(row)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    params = load_parameters(*PARAMETER_FILES)
    submerged = [s for s in strategies if s.technology == "submerged"
                 or isinstance(s, StagedStrategyConfig) and s.growout.technology == "submerged"]
    conventional = next(s for s in strategies if s.scenario_id == "conventional")
    rows = []
    for beta in BETAS:
        run = [conventional, *(with_beta(s, beta) for s in submerged)]
        summary, weekly, _, _ = compare(site, profile, cfg, run, cycle_id=cycle_id,
                                        max_extension_weeks=MAX_EXTENSION_WEEKS)
        data = economic_input(weekly, summary, run)
        info = summary.set_index("scenario_id")
        for s in run:
            book = ledger(data.loc[data.scenario_id.eq(s.scenario_id)], plant(s, cfg), params,
                          value(params, "fallow_weeks"),
                          value(params, f"red_area_capacity_cut_share.po{int(row.production_area_code)}"))
            rows.append(dict(key=row.key, beta=beta, scenario_id=s.scenario_id,
                             retained_lice_share=info.at[s.scenario_id, "retained_lice_share"],
                             policy_status=info.at[s.scenario_id, "policy_status"], **evaluate(book, params)))
    return pd.DataFrame(rows)


def main(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    excluded = set(pd.read_csv(ROOT / "outputs/all_cycles/excluded.csv").key)
    cycles = [r._asdict() for r in load_cycles().itertuples(index=False) if r.key not in excluded]
    with ProcessPoolExecutor(workers) as pool:
        out = pd.concat(pool.map(cycle, cycles), ignore_index=True)
    out.to_csv(OUT / "removal_rule.csv", index=False)
    lcop = out.pivot_table(index=["key", "beta"], columns="scenario_id", values="lcop_nok_per_kg_gutted")
    gap = lcop.drop(columns="conventional").sub(lcop["conventional"], axis=0).stack().rename("gap").reset_index()
    by = gap.groupby(["scenario_id", "beta"]).gap
    summary = pd.DataFrame({"median_gap": by.median(), "p10_gap": by.quantile(.1), "p90_gap": by.quantile(.9),
                            "share_cheaper": by.apply(lambda g: (g < 0).mean()),
                            "median_kept_share": out[out.scenario_id.ne("conventional")]
                            .groupby(["scenario_id", "beta"]).retained_lice_share.median()}).round(3)
    summary.to_csv(OUT / "removal_rule_summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Submerged removal-rule sensitivity.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
