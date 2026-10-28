"""Sensitivity of the submerged result to the treatment-removal rule (biology rerun).

Submerged keeps a share s = R^beta of eligible lice treatment weeks, where R is the lice
exposure at 15-30 m relative to 1-15 m (base beta = 0.5). This reruns conventional and
submerged for each complete cycle in outputs/all_cycles with beta = 0.25 (more treatments kept)
and beta = 1 (fewer kept) and prices them with the base economic parameters.

Writes outputs/sensitivity/removal_rule.csv (per cycle and beta) and removal_rule_summary.csv.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from scenarios.runner import compare
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value
from economics.cashflows import ledger, evaluate
from run_all import PARAMETER_FILES, MAX_EXTENSION_WEEKS, load_cycles, model_inputs, plant

BETAS = [0.25, 0.5, 1.0]
OUT = ROOT / "outputs/sensitivity"


def cycle(row):
    row = pd.Series(row)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    params = load_parameters(*PARAMETER_FILES)
    by_id = {s.scenario_id: s for s in strategies}
    rows = []
    for beta in BETAS:
        pair = [by_id["conventional_matched"], replace(by_id["submerged"], lice_exposure_power=beta)]
        summary, weekly, _, _ = compare(site, profile, cfg, pair, operational=True, cycle_id=cycle_id,
                                        max_extension_weeks=MAX_EXTENSION_WEEKS)
        data = economic_input(weekly, summary, pair, cfg)
        info = summary.set_index("scenario_id")
        for s in pair:
            book = ledger(data.loc[data.scenario_id.eq(s.scenario_id)], plant(s, cfg), params,
                          value(params, "fallow_weeks"),
                          value(params, f"red_area_capacity_cut_share.po{int(row.production_area_code)}"))
            rows.append(dict(key=row.key, beta=beta, scenario_id=s.scenario_id,
                             retained_lice_share=info.at["submerged", "retained_lice_share"],
                             policy_status=info.at[s.scenario_id, "policy_status"], **evaluate(book, params)))
    return pd.DataFrame(rows)


def main(workers=18):
    OUT.mkdir(parents=True, exist_ok=True)
    excluded = set(pd.read_csv(ROOT / "outputs/all_cycles/excluded.csv").key)
    cycles = [r._asdict() for r in load_cycles().itertuples(index=False) if r.key not in excluded]
    with ProcessPoolExecutor(workers) as pool:
        out = pd.concat(pool.map(cycle, cycles), ignore_index=True)
    out.to_csv(OUT / "removal_rule.csv", index=False)
    lcop = out.pivot_table(index=["key", "beta"], columns="scenario_id", values="lcop_nok_per_kg_gutted")
    gap = (lcop["submerged"] - lcop["conventional_matched"]).unstack("beta")
    summary = pd.DataFrame({"median_gap": gap.median(), "p10_gap": gap.quantile(.1), "p90_gap": gap.quantile(.9),
                            "share_cheaper": (gap < 0).mean(),
                            "median_kept_share": out.groupby("beta").retained_lice_share.median()}).round(3)
    summary.to_csv(OUT / "removal_rule_summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
