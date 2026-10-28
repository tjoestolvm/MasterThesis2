"""Sensitivity of the submerged result to the treatment-removal rule (biology rerun).

Submerged keeps a share s = R^beta of eligible lice treatment weeks, where R is the lice
exposure at 15-30 m relative to 1-15 m (base beta = 0.5). This reruns conventional and
submerged for each case-site cycle with beta = 0.25 (more treatments kept) and beta = 1
(fewer kept) and prices them with the base economic parameters.
"""
from dataclasses import replace
from pathlib import Path
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig
from scenarios.runner import compare
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value
from economics.cashflows import ledger, evaluate
from run_economic_comparison import PARAMETER_FILES
from run_strategy_comparison import MAX_EXTENSION_WEEKS

CYCLES = [("naveide", 4), ("naveide", 5), ("rundreimstranda", 5), ("kaholmen", 4), ("kaholmen", 5),
          ("skarvberget", 3), ("skarvberget", 4)]
BETAS = [0.25, 0.5, 1.0]
OUT = ROOT / "outputs/sensitivity"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    params = load_parameters(*PARAMETER_FILES)
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    settings = {r["scenario_id"]: StrategyConfig(**r)
                for r in json.loads((ROOT / "config/scenarios/naveide.json").read_text(encoding="utf-8"))}
    rows = []
    for site_key, cycle_id in CYCLES:
        entry = sites[site_key]
        cfg = replace(ModelConfig(), locality_id=entry["locality_id"], harvest_policy="whole_cohort",
                      **json.loads((ROOT / entry["setup"]).read_text(encoding="utf-8")))
        site = load_site_data(ROOT / entry["lusedata"], cfg.locality_id)
        profile = pd.read_csv(ROOT / entry["preventlice"], parse_dates=["date"])
        for beta in BETAS:
            strategies = [settings["conventional_matched"], replace(settings["submerged"], lice_exposure_power=beta)]
            summary, weekly, _, _ = compare(site, profile, cfg, strategies, operational=True, cycle_id=cycle_id,
                                            max_extension_weeks=MAX_EXTENSION_WEEKS)
            data = economic_input(weekly, summary, strategies, cfg)
            info = summary.set_index("scenario_id")
            for s in strategies:
                book = ledger(data.loc[data.scenario_id.eq(s.scenario_id)], [(s.technology, s.model_config(cfg).cages)],
                              params, value(params, f"sites.{site_key}.fallow_weeks"),
                              value(params, f"sites.{site_key}.red_area_capacity_cut_share"))
                rows.append(dict(site=site_key, cycle=cycle_id, beta=beta, scenario_id=s.scenario_id,
                                 retained_lice_share=info.at["submerged", "retained_lice_share"],
                                 policy_status=info.at[s.scenario_id, "policy_status"], **evaluate(book, params)))
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "removal_rule.csv", index=False)
    lcop = out.pivot_table(index=["site", "cycle", "beta"], columns="scenario_id", values="lcop_nok_per_kg_gutted")
    table = (lcop["submerged"] - lcop["conventional_matched"]).unstack("beta").round(2)
    table.columns = [f"gap_beta_{b:g}" for b in table.columns]
    shares = out.pivot_table(index=["site", "cycle"], columns="beta", values="retained_lice_share").round(2)
    shares.columns = [f"kept_share_beta_{b:g}" for b in shares.columns]
    table = table.join(shares)
    table.to_csv(OUT / "removal_rule_summary.csv")
    print(table.to_string())


if __name__ == "__main__":
    main()
