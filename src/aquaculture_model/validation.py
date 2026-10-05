"""Cycle identification and historical validation using one shared configuration."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .biology import run_simulation
from .config import ModelConfig

CYCLE_COLUMNS = [
    "cycle_id", "cycle_start", "cycle_last_active_week", "observed_fallow_start",
    "observed_fallow_end", "active_weeks_observed", "preceded_by_fallow",
    "followed_by_fallow", "complete_cycle",
]
SUMMARY_COLUMNS = [
    "cycle_id", "observed_start_date", "observed_fallow_start",
    "observed_cycle_length_weeks", "modeled_5kg_date", "harvest_error_weeks",
    "first_MAB_violation_date", "mean_weight_at_observed_fallow_kg",
    "final_fish_count", "survival_percent", "biomass_at_observed_fallow_kg",
    "cumulative_feed_kg", "treatment_event_count", "treatment_week_count",
    "treatment_weighted_exposure", "harvest_status", "temperature_imputed_weeks",
    "density_violation_week_count", "MAB_violation_week_count",
    "cumulative_baseline_deaths", "cumulative_treatment_deaths",
    "treatment_mortality_unresolved_event_count", "treatment_overlap_ambiguous_week_count",
    "pre_mortality_MAB_violation_week_count", "pre_mortality_density_violation_week_count",
    "treatment_zero_or_unknown_coverage_event_count",
]


def detect_cycles(df: pd.DataFrame) -> pd.DataFrame:
    """Find weekly active runs bracketed by adjacent reported fallow weeks.

    Unknown states and calendar gaps break runs. Both boundaries must be
    observed to call a cycle complete; IDs also include censored active runs.
    """
    x = df.sort_values("date").reset_index(drop=True)
    if x["date"].isna().any() or x["date"].duplicated().any():
        raise ValueError("Cycle detection requires unique, valid weekly dates.")
    states = [None if pd.isna(v) else bool(v) for v in x["is_fallow_clean"]]
    dates = x["date"].tolist()

    def adjacent(a, b):
        return dates[b] - dates[a] == pd.Timedelta(days=7)

    records = []
    i = 0
    while i < len(x):
        if states[i] is not False:
            i += 1
            continue
        start = i
        while i + 1 < len(x) and states[i + 1] is False and adjacent(i, i + 1):
            i += 1
        end = i
        before = start > 0 and states[start - 1] is True and adjacent(start - 1, start)
        after = end + 1 < len(x) and states[end + 1] is True and adjacent(end, end + 1)
        fallow_start = fallow_end = pd.NaT
        if after:
            j = end + 1
            fallow_start = dates[j]
            while j + 1 < len(x) and states[j + 1] is True and adjacent(j, j + 1):
                j += 1
            fallow_end = dates[j] + pd.Timedelta(days=7)
        records.append(dict(
            cycle_id=len(records) + 1, cycle_start=dates[start],
            cycle_last_active_week=dates[end], observed_fallow_start=fallow_start,
            observed_fallow_end=fallow_end, active_weeks_observed=end - start + 1,
            preceded_by_fallow=before, followed_by_fallow=after,
            complete_cycle=before and after,
        ))
        i += 1
    return pd.DataFrame(records, columns=CYCLE_COLUMNS)


def validate_cycles(site_data: pd.DataFrame, cfg: ModelConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replay complete cycles without stopping at harvest or constraints.

    Final active-week end state is at the fallow boundary; no fallow week is
    simulated. Harvest error = threshold date minus fallow date (negative is
    early). Dates are weekly end boundaries, without within-week interpolation.
    Unreached 5 kg dates/errors are null. Exposure sums weekly max coverage.
    """
    cycles = detect_cycles(site_data)
    results, summaries = [], []
    for c in cycles.loc[cycles["complete_cycle"].eq(True)].itertuples(index=False):
        active = site_data.loc[
            site_data["date"].between(c.cycle_start, c.cycle_last_active_week)
        ].sort_values("date")
        result = run_simulation(active, cfg, stop_at_harvest=False, stop_at_constraint=False)
        result.insert(0, "cycle_id", c.cycle_id)
        result["cumulative_feed_kg"] = result["feed_kg"].cumsum()
        result["cumulative_baseline_deaths"] = result["baseline_deaths"].cumsum()
        result["cumulative_treatment_deaths"] = result["treatment_deaths"].cumsum()
        results.append(result)
        last = result.iloc[-1]
        reached = result.loc[result["harvest_reached"], "state_date"]
        threshold = reached.iloc[0] if len(reached) else pd.NaT
        if cfg.initial_weight_g >= cfg.harvest_weight_g:
            threshold = c.cycle_start
        violations = result.loc[~result["mab_ok"], "state_date"]
        summaries.append(dict(
            cycle_id=c.cycle_id, observed_start_date=c.cycle_start,
            observed_fallow_start=c.observed_fallow_start,
            observed_cycle_length_weeks=(c.observed_fallow_start - c.cycle_start).days / 7,
            modeled_5kg_date=threshold,
            harvest_error_weeks=(threshold - c.observed_fallow_start).days / 7 if pd.notna(threshold) else np.nan,
            first_MAB_violation_date=violations.iloc[0] if len(violations) else pd.NaT,
            mean_weight_at_observed_fallow_kg=last["weight_end_g"] / 1000,
            final_fish_count=last["fish_end"],
            survival_percent=100 * last["fish_end"] / cfg.initial_fish,
            biomass_at_observed_fallow_kg=last["biomass_end_kg"],
            cumulative_feed_kg=result["feed_kg"].sum(),
            treatment_event_count=int(result["treatment_count"].sum()),
            treatment_week_count=int(result["treatment_count"].gt(0).sum()),
            treatment_weighted_exposure=result["treatment_coverage"].sum(),
            harvest_status="reached" if pd.notna(threshold) else "not_reached_by_observed_fallow",
            temperature_imputed_weeks=int((~result["temperature_observed"]).sum()),
            density_violation_week_count=int((~result["density_ok"]).sum()),
            MAB_violation_week_count=int((~result["mab_ok"]).sum()),
            cumulative_baseline_deaths=result["baseline_deaths"].sum(),
            cumulative_treatment_deaths=result["treatment_deaths"].sum(),
            treatment_mortality_unresolved_event_count=int(result["treatment_mortality_unresolved_event_count"].sum()),
            treatment_overlap_ambiguous_week_count=int(result["treatment_overlap_ambiguous"].sum()),
            pre_mortality_MAB_violation_week_count=int((~result["pre_mortality_mab_ok"]).sum()),
            pre_mortality_density_violation_week_count=int((~result["pre_mortality_density_ok"]).sum()),
            treatment_zero_or_unknown_coverage_event_count=int(result["treatment_zero_or_unknown_coverage_event_count"].sum()),
        ))
    return (
        pd.concat(results, ignore_index=True) if results else pd.DataFrame(),
        pd.DataFrame(summaries, columns=SUMMARY_COLUMNS),
    )


def plot_validation(results, summary, cfg, output_dir):
    """Write four standalone figures; unavailable timing errors stay explicit."""
    from pathlib import Path
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    if summary.empty:
        raise ValueError("No complete cycles available to plot.")
    labels = [f"C{c.cycle_id}\n{c.observed_start_date.year}" for c in summary.itertuples()]
    colors = {c: f"C{i}" for i, c in enumerate(summary.cycle_id)}
    for column, divisor, limit, ylabel, filename, target_label in [
        ("weight_end_g", 1000, cfg.harvest_weight_g / 1000, "Mean fish weight (kg)", "weight_all_cycles_with_fallow.png", "5 kg target"),
        ("biomass_end_kg", 1000, cfg.site_mab_kg / 1000, "Biomass (tonnes)", "biomass_all_cycles_with_fallow.png", "3,120 t MAB"),
    ]:
        fig, ax = plt.subplots(figsize=(12, 5))
        for c in summary.itertuples():
            g = results.loc[results.cycle_id.eq(c.cycle_id)]
            color = colors[c.cycle_id]
            initial = cfg.initial_weight_g if column == "weight_end_g" else cfg.initial_weight_g * cfg.initial_fish / 1000
            ax.plot([c.observed_start_date, *g.state_date], [initial / divisor, *(g[column] / divisor)], color=color, label=f"Cycle {c.cycle_id}")
            ax.axvline(c.observed_fallow_start, color=color, ls=":", alpha=.7)
            ax.scatter(g.state_date.iloc[-1], g[column].iloc[-1] / divisor, color=color, marker="x", zorder=3)
        ax.axhline(limit, color="black", ls="--", label=target_label)
        ax.plot([], [], color="grey", ls=":", label="Observed fallowing starts")
        ax.set(xlabel="Date (weekly end states)", ylabel=ylabel, title="Naveide historical replay: unharvested trajectory")
        ax.legend(fontsize=8, ncol=2)
        fig.tight_layout()
        fig.savefig(output / filename, dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    for i, c in enumerate(summary.itertuples()):
        if pd.notna(c.harvest_error_weeks):
            ax.bar(i, c.harvest_error_weeks, color=colors[c.cycle_id])
            ax.annotate(f"{c.harvest_error_weeks:g}", (i, c.harvest_error_weeks), xytext=(0, -14), textcoords="offset points", ha="center")
        else:
            ax.text(i, .5, "Not reached\nby fallowing", ha="center", fontsize=9)
    ax.axhline(0, color="black", lw=.8)
    ax.set_xticks(range(len(labels)), labels)
    ax.set(xlim=(-.6, len(labels) - .4), ylabel="Modeled 5 kg date minus fallowing (weeks)", title="Harvest timing error (negative = earlier)")
    errors = summary.harvest_error_weeks.dropna()
    low = min(0.0, errors.min()) if len(errors) else 0.0
    high = max(0.0, errors.max()) if len(errors) else 0.0
    padding = max(3.0, (high - low) * .25)
    ax.set_ylim(low - padding, high + padding)
    fig.tight_layout()
    fig.savefig(output / "harvest_timing_error.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for i, c in enumerate(summary.itertuples()):
        color = colors[c.cycle_id]
        axes[0].scatter(i, c.observed_cycle_length_weeks, marker="x", color="black", label="Observed fallowing" if i == 0 else None)
        if pd.notna(c.modeled_5kg_date):
            weeks = (c.modeled_5kg_date - c.observed_start_date).days / 7
            axes[0].scatter(i, weeks, color=color, marker="o")
            axes[0].plot([i, i], [weeks, c.observed_cycle_length_weeks], color=color)
        else:
            axes[0].annotate("5 kg not reached", (i, c.observed_cycle_length_weeks), xytext=(0, -18), textcoords="offset points", ha="center", fontsize=8)
        axes[1].bar(i, c.mean_weight_at_observed_fallow_kg, color=color)
    axes[0].scatter([], [], color="grey", label="Modeled 5 kg")
    axes[0].set(ylabel="Weeks from observed start", title="Modeled threshold vs observed fallowing")
    axes[0].legend(fontsize=8)
    axes[0].margins(x=.2, y=.25)
    axes[1].axhline(cfg.harvest_weight_g / 1000, color="black", ls="--", label="5 kg target")
    axes[1].set(ylabel="Modeled mean weight (kg)", title="Model state at observed fallowing")
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.set_xticks(range(len(labels)), labels)
    fig.suptitle("Same parameters in every cycle; observed fish weights are unavailable", fontsize=11)
    fig.tight_layout()
    fig.savefig(output / "model_vs_observed_fallow.png", dpi=180)
    plt.close(fig)
