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
    """Run every strategy over the complete cycles of a site (or only cycle `cycle_id`).

    Runs may continue up to `max_extension_weeks` beyond the observed fallowing so that every
    strategy can reach harvest. `schedule`, if given, replaces the cycle's treatment records
    (a function of the active weeks; break-even sweeps). A cycle is skipped unless every
    strategy can be prepared (complete temperature and lice profiles), so comparisons are
    matched. Returns (summary, weekly results).
    """
    ids = [s.scenario_id for s in strategies]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    cycles = detect_cycles(site)
    cycles = cycles.loc[cycles.complete_cycle]
    if cycle_id is not None:
        cycles = cycles.loc[cycles.cycle_id.eq(cycle_id)]
    if cycles.empty:
        raise ValueError("No observed complete cycle to run")
    summaries, weekly, problems = [], [], []
    for cycle in cycles.itertuples(index=False):
        active = site.loc[site.date.between(cycle.cycle_start, cycle.cycle_last_active_week)].copy()
        if max_extension_weeks:
            active = pd.concat([active, extension_weeks(site, profile, cycle, max_extension_weeks)],
                               ignore_index=True)
        # Strategy preparation needs the observed period (e.g. lice exposure is
        # averaged over the weeks the treatment records come from).
        active["beyond_observed_fallow"] = active.date.gt(cycle.cycle_last_active_week)
        if schedule is not None:
            active = schedule(active)
        try:
            prepared = [(s, *PREPARE[s.technology](active, profile, s, cfg)) for s in strategies]
        except ValueError as exc:
            problems.append(f"cycle {cycle.cycle_id}: {exc}")
            continue
        for strategy, data, exposure in prepared:
            if strategy.technology == "staged":
                result, summary = staged.run(data, strategy, cfg)
            else:
                result, status = run_cohort(data, strategy.model_config(cfg))
                summary = summarise(result, cfg.initial_fish, status)
            result["cycle_id"] = cycle.cycle_id
            result["beyond_observed_fallow"] = result.date.gt(cycle.cycle_last_active_week)
            reported = active.loc[active.date.isin(result.date), "intervention_count"].gt(0).sum()
            summary = summary.assign(
                cycle_id=cycle.cycle_id, initial_fish=cfg.initial_fish,
                weeks_beyond_observed_fallow=int(result.beyond_observed_fallow.sum()),
                treatment_weeks_removed=int(reported - result.treatment_count.gt(0).sum()),
                lice_exposure_ratio=exposure.get("lice_exposure_ratio", float("nan")),
                retained_lice_share=exposure.get("retained_lice_share", float("nan")))
            for frame in (result, summary):
                frame.insert(0, "scenario_id", strategy.scenario_id)
                frame.insert(1, "locality_id", cfg.locality_id)
            summaries.append(summary)
            weekly.append(result)
    if not summaries:
        raise ValueError("; ".join(problems))
    return pd.concat(summaries, ignore_index=True), pd.concat(weekly, ignore_index=True)
