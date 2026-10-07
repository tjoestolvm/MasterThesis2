"""Run the economic comparison for the production cycle ending in 2024."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from aquaculture_model import ModelConfig, detect_cycles
from aquaculture_model.io import load_site_data
from economics import EconomicsConfig, calculate_economic_comparison
from economics.report import write_economic_report
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import compare


def main() -> None:
    site = load_site_data(ROOT / "data/lusekoordinering/naveide_timeseries.csv", 11611)
    profile = pd.read_csv(ROOT / "data/PreventLice/site_11611_raw.csv", parse_dates=["date"])
    economics_values = json.loads((ROOT / "config/economics.json").read_text(encoding="utf-8"))
    economics_config = EconomicsConfig.from_mapping(economics_values)
    cycles = detect_cycles(site)
    target = cycles.loc[
        cycles.complete_cycle
        & (pd.to_datetime(cycles.observed_fallow_start).dt.year == economics_config.target_fallow_start_year)
    ]
    if len(target) != 1:
        raise RuntimeError(
            f"Expected one complete cycle with fallowing starting in "
            f"{economics_config.target_fallow_start_year}, found {len(target)}"
        )
    cycle = target.iloc[0]

    setup = json.loads((ROOT / "config/scenarios/naveide_setup.json").read_text(encoding="utf-8"))
    biological_config = replace(
        ModelConfig(),
        **setup,
        harvest_policy="cage_by_cage",
        harvest_weight_g=ModelConfig().operational_harvest_weight_g,
    )
    strategies = [
        StrategyConfig(**row)
        for row in json.loads((ROOT / "config/scenarios/naveide.json").read_text(encoding="utf-8"))
    ]
    strategies.extend(
        load_staged_strategy(ROOT / f"config/scenarios/{filename}", strategies)
        for filename in (
            "semi_closed_to_open.json",
            "semi_closed_to_open_700g.json",
            "semi_closed_to_open_1500g.json",
            "semi_closed_to_open_2000g.json",
            "semi_closed_to_submerged.json",
            "semi_closed_to_submerged_700g.json",
            "semi_closed_to_submerged_1500g.json",
            "semi_closed_to_submerged_2000g.json",
        )
    )
    summary, weekly, audit, exclusions = compare(
        site,
        profile,
        biological_config,
        strategies,
        operational=True,
        cycle_id=int(cycle.cycle_id),
    )
    if exclusions.shape[0] or summary.empty:
        raise RuntimeError(f"One or more strategies could not be evaluated: {exclusions.to_dict('records')}")
    transfer_events = pd.DataFrame(weekly.attrs.pop("transfer_events", []))
    weekly.attrs.pop("cage_results", None)
    cycle_active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)]
    breakdown, comparison = calculate_economic_comparison(
        weekly=weekly,
        operational_summary=summary,
        audit=audit,
        transfer_events=transfer_events,
        source_cycle=cycle_active,
        cycle_id=int(cycle.cycle_id),
        cycle_start=cycle.cycle_start,
        fallow_end=cycle.observed_fallow_end,
        biological_config=biological_config,
        economics_config=economics_config,
    )
    output = ROOT / "outputs/economics/naveide"
    output.mkdir(parents=True, exist_ok=True)
    breakdown.to_csv(output / "cost_breakdown.csv", index=False)
    comparison.to_csv(output / "economic_comparison.csv", index=False)
    report = output / "economic_report.html"
    write_economic_report(breakdown, comparison, report, weekly)
    print(f"Rapport: {report}")
    print(f"Detaljerte CSV-tabeller: {output}")


if __name__ == "__main__":
    main()
