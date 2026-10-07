"""Regenerate the first matched Naveide biological strategy comparison (no costs)."""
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
from aquaculture_model.outputs import COMPARISON, STRATEGY_DIAGNOSTIC, organise_output
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import compare
from scenarios.comparison import differences, plot_comparison, write_report


def main(*, operational=False):
    source=ROOT/"data/lusekoordinering/naveide_timeseries.csv"
    environmental=ROOT/"data/PreventLice/site_11611_raw.csv"
    settings=ROOT/"config/scenarios/naveide.json"
    setup=ROOT/"config/scenarios/naveide_setup.json"
    cfg=replace(ModelConfig(), **json.loads(setup.read_text(encoding="utf-8")))
    if operational:
        cfg=replace(cfg, harvest_policy="cage_by_cage", harvest_weight_g=cfg.operational_harvest_weight_g)
    strategies=[StrategyConfig(**row) for row in json.loads(settings.read_text(encoding="utf-8"))]
    staged_open_settings=[
        ROOT/"config/scenarios/semi_closed_to_open.json",
        ROOT/"config/scenarios/semi_closed_to_open_700g.json",
        ROOT/"config/scenarios/semi_closed_to_open_1500g.json",
        ROOT/"config/scenarios/semi_closed_to_open_2000g.json",
    ]
    staged_submerged_settings=[
        ROOT/"config/scenarios/semi_closed_to_submerged.json",
        ROOT/"config/scenarios/semi_closed_to_submerged_700g.json",
        ROOT/"config/scenarios/semi_closed_to_submerged_1500g.json",
        ROOT/"config/scenarios/semi_closed_to_submerged_2000g.json",
    ]
    if operational:
        strategies.extend(load_staged_strategy(path, strategies) for path in staged_open_settings)
        strategies.extend(load_staged_strategy(path, strategies) for path in staged_submerged_settings)
    output=ROOT/(COMPARISON if operational else STRATEGY_DIAGNOSTIC)
    output.mkdir(parents=True,exist_ok=True)
    manifest={"status":"running", "started_utc":datetime.now(timezone.utc).isoformat(),
              "run_mode":"operational" if operational else "diagnostic", "biological_config":asdict(cfg), "strategies":[asdict(s) for s in strategies],
              "effective_model_configs":{s.scenario_id:({stage:asdict(c) for stage,c in s.stage_configs(cfg).items()}
                  if s.technology == "staged" else asdict(s.model_config(cfg))) for s in strategies}}
    path=output/"run_manifest.json"
    path.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    try:
        site=load_site_data(source,cfg.locality_id)
        profile=pd.read_csv(environmental,parse_dates=["date"])
        summary,weekly,audit,exclusions=compare(site,profile,cfg,strategies,operational=operational)
        for name,frame in [("cycle_summary",summary),("weekly_results",weekly),
                           ("treatment_schedule_audit",audit),("excluded_cycles",exclusions),
                           *([] if operational else [("comparison_deltas",differences(summary))])]:
            frame.to_csv(output/f"{name}.csv",index=False)
        if operational:
            cage_results = pd.DataFrame(weekly.attrs.pop("cage_results", []))
            cage_results.to_csv(output/"cage_results.csv", index=False)
            cage_results.loc[cage_results.harvested_fish.gt(0)].to_csv(output/"harvest_events.csv", index=False)
            pd.DataFrame(weekly.attrs.pop("transfer_events", [])).to_csv(output/"transfer_events.csv", index=False)
            from scenarios.harvest_report import write_harvest_report
            write_harvest_report(weekly, summary, cfg, output)
        else:
            plot_comparison(weekly,summary,cfg,output)
            write_report(summary,exclusions,output)
        organise_output(output, "operational" if operational else "strategies")
        inputs=[source,environmental,settings,setup,Path(__file__),ROOT/"run_harvest_comparison.py",*sorted((ROOT/"src").rglob("*.py"))]
        if operational:
            inputs.extend([*staged_open_settings, *staged_submerged_settings])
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
    main()
