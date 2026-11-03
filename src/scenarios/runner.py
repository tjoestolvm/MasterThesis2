"""Matched-period strategy comparisons using the unmodified biological engine."""
import pandas as pd
from aquaculture_model import detect_cycles, run_cohort, summarise
from aquaculture_model.treatments import clear_treatments
from production_strategies import conventional, submerged, semi_closed, staged

PREPARE = {"conventional": conventional.prepare, "submerged": submerged.prepare,
           "semi_closed": semi_closed.prepare, "staged": staged.prepare}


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
    clear_treatments(extension, extension.index)
    return extension


def compare(site, profile, cfg, strategies, *, cycle_id=None, max_extension_weeks=0, schedule=None):
    """Compare strategies over complete cycles.

    Runs may continue up to `max_extension_weeks` beyond the observed fallowing
    boundary so that every strategy can reach harvest. `schedule`, if given, replaces
    the cycle's treatment records (a function of the active weeks; break-even sweeps).
    Returns (summary, weekly results, treatment-week audit, exclusions).
    """
    ids = [s.scenario_id for s in strategies]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    summaries, weekly, audits, exclusions = [], [], [], []
    cycles = detect_cycles(site)
    if cycle_id is not None:
        cycles = cycles.loc[cycles.cycle_id.eq(cycle_id) & cycles.complete_cycle]
        if cycles.empty:
            raise ValueError(f"Cycle {cycle_id} is not an observed complete cycle")
    for cycle in cycles.itertuples(index=False):
        if not cycle.complete_cycle:
            continue
        active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
        if max_extension_weeks:
            active = pd.concat([active, extension_weeks(site, profile, cycle, max_extension_weeks)],
                               ignore_index=True)
        # Strategy preparation needs the observed period (e.g. lice exposure is
        # averaged over the weeks the treatment records come from).
        active["beyond_observed_fallow"] = active.date.gt(cycle.cycle_last_active_week)
        if schedule is not None:
            active = schedule(active)
        prepared = []
        for strategy in strategies:
            try:
                prepared.append((strategy, *PREPARE[strategy.technology](active, profile, strategy, cfg)))
            except ValueError as exc:
                exclusions.append(dict(cycle_id=cycle.cycle_id, scenario_id=strategy.scenario_id, reason=str(exc)))
        # All strategies must have full exposure coverage for a matched comparison.
        if len(prepared) != len(strategies):
            continue
        for strategy, data, audit, exposure in prepared:
            if strategy.technology == "staged":
                result, summary = staged.run(data, strategy, cfg)
                audit = staged.stage_audit(audit, result)
            else:
                result, status = run_cohort(data, strategy.model_config(cfg))
                summary = summarise(result, cfg.initial_fish, status)
            if not audit.empty:
                audit = audit.loc[audit.date.le(result.date.iloc[-1])]
            result["cycle_id"] = cycle.cycle_id
            result["beyond_observed_fallow"] = result.date.gt(cycle.cycle_last_active_week)
            summary["observed_fallow_start"] = cycle.observed_fallow_start
            summary["cycle_id"] = cycle.cycle_id
            summary["weeks_beyond_observed_fallow"] = int(result.beyond_observed_fallow.sum())
            for frame in (result, summary):
                frame.insert(0, "scenario_id", strategy.scenario_id)
                frame.insert(1, "locality_id", cfg.locality_id)
            summary["initial_fish"] = cfg.initial_fish
            summary["treatment_weeks_removed"] = int((~audit.retained).sum()) if not audit.empty else 0
            for field in ("lice_exposure_ratio", "retained_lice_share"):
                summary[field] = exposure.get(field, float("nan"))
            if not audit.empty:
                audits.append(audit.assign(scenario_id=strategy.scenario_id, cycle_id=cycle.cycle_id))
            summaries.append(summary)
            weekly.append(result)
    if not summaries:
        raise ValueError("No complete cycles with temperature coverage for every strategy")
    return (pd.concat(summaries, ignore_index=True), pd.concat(weekly, ignore_index=True),
            pd.concat(audits, ignore_index=True) if audits else pd.DataFrame(), pd.DataFrame(exclusions))
