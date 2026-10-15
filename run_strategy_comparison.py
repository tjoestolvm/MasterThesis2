"""Regenerate the matched biological strategy comparison for one site (no costs)."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import sys
import pandas as pd
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"src"))
from aquaculture_model import ModelConfig
from aquaculture_model.outputs import COMPARISONS, STRATEGY_DIAGNOSTICS, organise_output
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import compare
from scenarios.comparison import differences, plot_comparison, write_report

SITES=ROOT/"config/sites.json"


def load_sites():
    return json.loads(SITES.read_text(encoding="utf-8"))


# Operational runs may continue past observed fallowing so every strategy can reach harvest.
MAX_EXTENSION_WEEKS=52


def main(*, site="naveide", operational=False, cycle_id=5, table_boundary_policy='clamp',
         max_extension_weeks=MAX_EXTENSION_WEEKS):
    sites=load_sites()
    if site not in sites:
        raise ValueError(f"Unknown site '{site}'; choose from {sorted(sites)} in config/sites.json")
    entry=sites[site]
    source=ROOT/entry["lusedata"]
    environmental=ROOT/entry["preventlice"]
    # Technology definitions are shared by every site; only the setup differs.
    settings=ROOT/"config/scenarios/naveide.json"
    setup=ROOT/entry["setup"]
    cfg=replace(ModelConfig(), locality_id=entry["locality_id"], **json.loads(setup.read_text(encoding="utf-8")))
    cfg=replace(cfg, growth_table_boundary_policy=table_boundary_policy)
    if operational:
        cfg=replace(cfg, harvest_policy="whole_cohort")
    strategies=[StrategyConfig(**row) for row in json.loads(settings.read_text(encoding="utf-8"))]
    # Staged strategies: semi-closed nursery, then open or submerged grow-out, at several transfer weights.
    staged_settings=[ROOT/f"config/scenarios/semi_closed_to_{growout}{weight}.json"
                     for growout in ("open", "submerged") for weight in ("", "_700g", "_1500g", "_2000g")]
    if operational:
        strategies.extend(load_staged_strategy(path, strategies) for path in staged_settings)
    output=ROOT/(COMPARISONS if operational else STRATEGY_DIAGNOSTICS)/site
    if operational:
        output = output / f"cycle_{cycle_id}"
    output.mkdir(parents=True,exist_ok=True)
    manifest={"status":"running", "started_utc":datetime.now(timezone.utc).isoformat(),
              "site":dict(entry, key=site),
              "run_mode":"operational" if operational else "diagnostic", "biological_config":asdict(cfg), "strategies":[asdict(s) for s in strategies],
              "effective_model_configs":{s.scenario_id:({stage:asdict(c) for stage,c in s.stage_configs(cfg).items()}
                  if s.technology == "staged" else asdict(s.model_config(cfg))) for s in strategies}}
    manifest["selected_cycle_id"] = cycle_id if operational else None
    manifest["max_extension_weeks"] = max_extension_weeks if operational else 0
    path=output/"run_manifest.json"
    path.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    try:
        site=load_site_data(source,cfg.locality_id)
        profile=pd.read_csv(environmental,parse_dates=["date"])
        summary,weekly,audit,exclusions=compare(site,profile,cfg,strategies,operational=operational,
                                              cycle_id=cycle_id if operational else None,
                                              max_extension_weeks=max_extension_weeks if operational else 0)
        for name,frame in [("cycle_summary",summary),("weekly_results",weekly),
                           ("treatment_schedule_audit",audit),("excluded_cycles",exclusions),
                           *([] if operational else [("comparison_deltas",differences(summary))])]:
            frame.to_csv(output/f"{name}.csv",index=False)
        if operational:
            cage_results = pd.DataFrame(weekly.attrs.pop("cage_results", []))
            cage_results.to_csv(output/"cage_results.csv", index=False)
            cage_results.loc[cage_results.harvested_fish.gt(0)].to_csv(output/"harvest_events.csv", index=False)
            pd.DataFrame(weekly.attrs.pop("transfer_events", [])).to_csv(output/"transfer_events.csv", index=False)
            from scenarios.economic_input import economic_input
            lice = pd.to_numeric(site.set_index("date")["adult_female_lice"], errors="coerce")
            economic_input(weekly, summary, strategies, cfg, site_lice=lice).to_csv(output/"economic_input.csv", index=False)
            from scenarios.cycle_report import write_cycle_report
            write_cycle_report(weekly, summary, cfg, strategies, output, site_name=entry["name"], site_key=site)
            (output / "details").mkdir(exist_ok=True)
            (output / "cycle_summary.csv").replace(output / "details/cycle_summary.csv")
        else:
            plot_comparison(weekly,summary,cfg,output,site_name=entry["name"])
            write_report(summary,exclusions,output,site_name=entry["name"])
        organise_output(output, "operational" if operational else "strategies")
        inputs=[source,environmental,settings,setup,SITES,Path(__file__),ROOT/"run_harvest_comparison.py",*sorted((ROOT/"src").rglob("*.py"))]
        if operational:
            inputs.extend(staged_settings)
        inputs += [ROOT/cfg.growth_table_path, ROOT/'data/growth/skretting_2012_source.json']
        manifest.update(status="complete",finished_utc=datetime.now(timezone.utc).isoformat(),
                        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                        outputs=sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()))
    except Exception as exc:
        manifest.update(status="failed",error=str(exc))
        raise
    finally:
        path.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    columns = (["cycle_id","scenario_id","policy_status","end_date","harvested_biomass_kg"] if operational else
               ["cycle_id","scenario_id","mean_weight_at_observed_fallow_kg","survival_percent",
                "cumulative_treatment_deaths","modeled_5kg_date","first_MAB_violation_date"])
    print(summary[columns].to_string(index=False))
    print(f"Results: {output}")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Regenerate the unharvested diagnostic strategy comparison.")
    parser.add_argument("--site",default="naveide",help="Site key in config/sites.json (default: naveide)")
    main(site=parser.parse_args().site)
