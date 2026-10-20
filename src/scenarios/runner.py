"""Matched-period strategy comparisons using the unmodified biological engine."""
import pandas as pd
from aquaculture_model import detect_cycles, validate_cycles
from aquaculture_model.cage_harvest import SharedRows
from production_strategies import conventional, submerged, semi_closed, staged
from production_strategies.submerged import INTERVENTION_FIELDS


def extension_weeks(site, profile, cycle, max_weeks):
    """Weeks after the last observed active week, so production can reach harvest.

    Weeks must be consecutive and fully covered by the environmental profile; the
    extension stops at the first gap. The site was fallow (or holding another
    cohort), so no intervention records are carried into this cohort's extension.
    """
    later = site.loc[site.date.gt(cycle.cycle_last_active_week)].sort_values("date")
    if profile is not None and not profile.empty:
        later = later.loc[later.date + pd.Timedelta(days=6) <= profile.date.max()]
        # A week with any missing profile temperature is a gap: stop before it.
        missing = profile.loc[profile["meanTemp"].isna(), "date"] if "meanTemp" in profile else pd.Series(dtype="datetime64[ns]")
        if not missing.empty:
            later = later.loc[later.date.lt(missing.min() - pd.Timedelta(days=6))
                              | later.date.gt(missing.max())]
    rows, previous = [], cycle.cycle_last_active_week
    for _, row in later.iterrows():
        if len(rows) >= max_weeks or row.date - previous != pd.Timedelta(days=7):
            break
        rows.append(row)
        previous = row.date
    extension = pd.DataFrame(rows, columns=site.columns)
    extension["intervention_count"] = 0
    for field in INTERVENTION_FIELDS:
        if field in extension:
            extension[field] = ""
    return extension


def compare(site, profile, cfg, strategies, *, operational=False, cycle_id=None, max_extension_weeks=0):
    """Compare strategies over complete cycles.

    Operational runs may continue up to `max_extension_weeks` beyond the observed
    fallowing boundary so that every strategy can reach harvest; diagnostic runs
    always stop at the observed boundary.
    """
    ids = [s.scenario_id for s in strategies]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    summaries, weekly, audits, exclusions = [], [], [], []
    cage_rows = []
    transfer_rows = []
    cycles = detect_cycles(site)
    if cycle_id is not None:
        cycles = cycles.loc[cycles.cycle_id.eq(cycle_id) & cycles.complete_cycle]
        if cycles.empty:
            raise ValueError(f"Cycle {cycle_id} is not an observed complete cycle")
    for cycle in cycles.itertuples(index=False):
        if not cycle.complete_cycle:
            continue
        active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
        if operational and max_extension_weeks:
            active = pd.concat([active, extension_weeks(site, profile, cycle, max_extension_weeks)],
                               ignore_index=True)
        # Strategy preparation needs the observed period (e.g. lice exposure is
        # averaged over the weeks the treatment records come from).
        active["beyond_observed_fallow"] = active.date.gt(cycle.cycle_last_active_week)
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
                    if not audit.empty:
                        is_nursery = audit.date.isin(result.loc[result.stage.eq("nursery"), "date"])
                        if audit.stage.eq("growout").any():
                            # Submerged grow-out: keep each stage's own audit rows for its own weeks.
                            audit = audit.loc[audit.stage.eq("nursery").eq(is_nursery)].copy()
                        else:
                            audit.loc[~is_nursery, "retained"] = True
                            audit.loc[~is_nursery, "eligibility_reason"] = "open_stage_historical_episode_retained"
                            audit["stage"] = is_nursery.map({True:"nursery", False:"growout"})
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
            result["beyond_observed_fallow"] = result.date.gt(cycle.cycle_last_active_week)
            summary["cycle_id"] = cycle.cycle_id
            summary["weeks_beyond_observed_fallow"] = int(result.beyond_observed_fallow.sum())
            for frame in (result, summary):
                frame.insert(0, "scenario_id", strategy.scenario_id)
                frame.insert(1, "locality_id", cfg.locality_id)
                frame["temperature_source"] = strategy.temperature_source
            summary["depth_min_m"] = strategy.depth_min_m if strategy.temperature_source != "original" else float("nan")
            summary["depth_max_m"] = strategy.depth_max_m if strategy.temperature_source != "original" else float("nan")
            summary["site_feasibility"] = "unverified_60m_requirement" if strategy.minimum_site_depth_m is not None else "existing_setup_assumption"
            for name in ("initial_fish", "initial_weight_g", "cages", "cage_volume_m3", "max_density_kg_m3", "site_mab_kg", "max_fish_per_cage", "baseline_cycle_mortality", "mortality_reference_weeks"):
                summary[name] = getattr(scenario_cfg, name)
            if strategy.technology == "staged":
                stage_configs = strategy.stage_configs(cfg)
                summary["configuration_scope"] = "stage_specific; see manifest"
                for field in ("cages", "cage_volume_m3", "max_density_kg_m3", "max_fish_per_cage", "baseline_cycle_mortality"):
                    summary[field] = float("nan")
                    for stage, stage_cfg in stage_configs.items():
                        summary[stage+"_"+field] = getattr(stage_cfg, field)
            summary["eligible_episodes"] = int(audit.eligible.sum()) if not audit.empty else 0
            summary["retained_eligible_episodes"] = int((audit.eligible & audit.retained).sum()) if not audit.empty else 0
            summary["removed_episodes"] = int((~audit.retained).sum()) if not audit.empty else 0
            summary["removed_records"] = int(audit.loc[~audit.retained, "source_event_count"].sum()) if not audit.empty else 0
            for field in ("lice_exposure_ratio", "retained_lice_share"):
                summary[field] = (audit[field].dropna().iloc[0] if field in audit and audit[field].notna().any()
                                  else float("nan"))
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
    combined.attrs["cage_results"] = SharedRows(cage_rows)
    combined.attrs["transfer_events"] = SharedRows(transfer_rows)
    return (pd.concat(summaries, ignore_index=True), combined,
            pd.concat(audits, ignore_index=True) if audits else pd.DataFrame(), pd.DataFrame(exclusions))
