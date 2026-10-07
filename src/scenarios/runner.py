"""Matched-period strategy comparisons using the unmodified biological engine."""
import pandas as pd
from aquaculture_model import detect_cycles, validate_cycles
from production_strategies import conventional, submerged, semi_closed, staged


def compare(site, profile, cfg, strategies, *, operational=False, cycle_id=None):
    ids = [s.scenario_id for s in strategies]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    if cycle_id is not None and (
        not isinstance(cycle_id, int) or isinstance(cycle_id, bool) or cycle_id < 1
    ):
        raise ValueError("cycle_id must be a positive integer or None")
    summaries, weekly, audits, exclusions = [], [], [], []
    cage_rows = []
    transfer_rows = []
    for cycle in detect_cycles(site).itertuples(index=False):
        if not cycle.complete_cycle:
            continue
        if cycle_id is not None and cycle.cycle_id != cycle_id:
            continue
        active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
        prepared = []
        for strategy in strategies:
            try:
                if strategy.technology == "staged":
                    if not operational:
                        raise ValueError("Staged strategy currently supports operational comparison only")
                    data, audit = staged.prepare(active, profile, strategy, cfg)
                elif strategy.technology == "semi_closed":
                    data, audit = semi_closed.prepare(active, profile, strategy, strategy.model_config(cfg))
                elif strategy.technology == "submerged":
                    data, audit = submerged.prepare(active, profile, strategy, cfg)
                else:
                    data = conventional.prepare(active, profile, strategy)
                    audit = pd.DataFrame()
                prepared.append((strategy, data, audit))
            except ValueError as exc:
                exclusions.append(dict(cycle_id=cycle.cycle_id, scenario_id=strategy.scenario_id, reason=str(exc)))
        # All strategies must have full exposure coverage for a matched comparison.
        if len(prepared) != len(strategies):
            continue
        boundaries = site.loc[site.date.isin([cycle.cycle_start-pd.Timedelta(days=7), cycle.observed_fallow_start])]
        for strategy, data, audit in prepared:
            scenario_cfg = strategy.model_config(cfg)
            if not operational:
                replay = pd.concat([boundaries, data]).sort_values("date")
            if operational:
                from aquaculture_model.harvest import run_operational
                if strategy.technology == "staged":
                    result, summary = staged.run(data, strategy, cfg)
                else:
                    result, summary = run_operational(data, scenario_cfg)
                for row in result.attrs.pop("transfer_events", []):
                    transfer_rows.append(dict(row, cycle_id=cycle.cycle_id, scenario_id=strategy.scenario_id, locality_id=cfg.locality_id))
                for row in result.attrs.pop("cage_results", []):
                    cage_rows.append(dict(row, cycle_id=cycle.cycle_id, scenario_id=strategy.scenario_id, locality_id=cfg.locality_id))
                summary["observed_fallow_start"] = cycle.observed_fallow_start
                audit = audit.loc[audit.date.le(result.date.iloc[-1])].copy() if not audit.empty else audit
            else:
                result, summary = validate_cycles(replay, scenario_cfg)
            result["cycle_id"] = cycle.cycle_id
            summary["cycle_id"] = cycle.cycle_id
            for frame in (result, summary):
                frame.insert(0, "scenario_id", strategy.scenario_id)
                frame.insert(1, "locality_id", cfg.locality_id)
                frame["temperature_source"] = strategy.temperature_source
            summary["depth_min_m"] = strategy.depth_min_m if strategy.temperature_source != "original" else float("nan")
            summary["depth_max_m"] = strategy.depth_max_m if strategy.temperature_source != "original" else float("nan")
            summary["minimum_site_depth_m"] = (
                strategy.minimum_site_depth_m
                if strategy.minimum_site_depth_m is not None
                else float("nan")
            )
            summary["site_feasibility"] = "unverified_60m_requirement" if strategy.minimum_site_depth_m is not None else "existing_setup_assumption"
            for name in ("initial_fish", "initial_weight_g", "cages", "cage_volume_m3", "max_density_kg_m3", "site_mab_kg", "max_fish_per_cage", "baseline_cycle_mortality", "mortality_reference_weeks"):
                summary[name] = getattr(scenario_cfg, name)
            if strategy.technology == "staged":
                stage_configs = strategy.stage_configs(cfg)
                summary["configuration_scope"] = "stage_specific; see manifest"
                summary["nursery_technology"] = strategy.nursery.technology
                summary["growout_technology"] = strategy.growout.technology
                for field in ("cages", "cage_volume_m3", "max_density_kg_m3", "max_fish_per_cage", "baseline_cycle_mortality"):
                    summary[field] = float("nan")
                    for stage, stage_cfg in stage_configs.items():
                        summary[stage+"_"+field] = getattr(stage_cfg, field)
            summary["eligible_episodes"] = int(audit.eligible.sum()) if not audit.empty else 0
            summary["retained_eligible_episodes"] = int((audit.eligible & audit.retained).sum()) if not audit.empty else 0
            summary["removed_episodes"] = int((~audit.retained).sum()) if not audit.empty else 0
            summary["removed_records"] = int(audit.loc[~audit.retained, "source_event_count"].sum()) if not audit.empty else 0
            summary["mean_exposure_temperature_c"] = result.temperature_c.mean()
            if not audit.empty:
                audit.insert(0, "scenario_id", strategy.scenario_id)
                audit.insert(1, "cycle_id", cycle.cycle_id)
                audits.append(audit)
            summaries.append(summary)
            weekly.append(result)
    if not summaries:
        raise ValueError("No complete cycles with temperature coverage for every strategy")
    combined = pd.concat(weekly, ignore_index=True)
    combined.attrs["cage_results"] = cage_rows
    combined.attrs["transfer_events"] = transfer_rows
    return (pd.concat(summaries, ignore_index=True), combined,
            pd.concat(audits, ignore_index=True) if audits else pd.DataFrame(), pd.DataFrame(exclusions))
