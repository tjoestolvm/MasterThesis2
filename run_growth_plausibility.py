"""Conditional growth-only replay across localities; no site-capacity claims."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from aquaculture_model import ModelConfig, validate_cycles
from aquaculture_model.localities import discover_exports, audit_site
from aquaculture_model.treatments import treatment_events


def analyse(data_dir):
    """Run identical biology and a declared eight-cage coverage scenario.

    The full engine is reused, but only individual growth outputs are exported.
    Constraints never stop validation; fish counts/volumes do not affect the
    current mean-weight equation. A second replay removes treatment records to
    isolate their modeled contribution; it is not a proposed alternative model.
    """
    base = ModelConfig()
    summaries, trajectories = [], []
    for locality_id, path in sorted(discover_exports(data_dir).items()):
        site, inventory, diagnostics = audit_site(path, locality_id)
        cfg = replace(base, locality_id=locality_id)
        result, summary = validate_cycles(site, cfg)
        if summary.empty:
            continue
        untreated = site.copy()
        untreated["intervention_count"] = 0
        untreated["intervention_methods"] = ""
        untreated["intervention_notes"] = ""
        _, untreated_summary = validate_cycles(untreated, cfg)
        untreated_weights = untreated_summary.set_index("cycle_id").mean_weight_at_observed_fallow_kg
        columns = [
            "cycle_id", "observed_start_date", "observed_fallow_start",
            "observed_cycle_length_weeks", "modeled_5kg_date", "harvest_error_weeks",
            "mean_weight_at_observed_fallow_kg", "treatment_event_count",
            "treatment_week_count", "treatment_weighted_exposure", "harvest_status",
            "temperature_imputed_weeks",
        ]
        summary = summary[columns].copy()
        summary.insert(0, "locality_id", locality_id)
        summary.insert(1, "locality_name", inventory["locality_name"])
        for col in ["observed_temperature_mean_c", "observed_temperature_max_c",
                    "observed_weeks_above_14c", "observed_weeks_at_or_above_18c"]:
            summary[col] = summary.cycle_id.map(diagnostics.set_index("cycle_id")[col])
        summary["weight_without_treatment_penalties_kg"] = summary.cycle_id.map(untreated_weights)
        summary["treatment_weight_difference_kg"] = (
            summary.weight_without_treatment_penalties_kg - summary.mean_weight_at_observed_fallow_kg
        )
        summary["weight_gap_from_5kg"] = summary.mean_weight_at_observed_fallow_kg - 5.0
        # Descriptive sensitivity subset based on the previously audited 1–3 week
        # episodes. This is not a biological minimum cycle length or data deletion.
        summary["isolated_active_episode_le_3_weeks"] = summary.observed_cycle_length_weeks.le(3)
        summary["endpoint_within_4_to_6kg_descriptive_band"] = summary.mean_weight_at_observed_fallow_kg.between(4, 6)
        summary["assumed_initial_weight_g"] = cfg.initial_weight_g
        summary["assumed_cages_for_coverage"] = cfg.cages
        cage_records, unknown_methods, unknown_scope = {}, {}, {}
        for c in summary.itertuples():
            period = site.loc[(site.date >= c.observed_start_date) & (site.date < c.observed_fallow_start)]
            events = [e for _, row in period.iterrows() for e in treatment_events(row, cfg)]
            cage_records[c.cycle_id] = sum("antall merder" in e["raw_note"].lower() for e in events)
            unknown_methods[c.cycle_id] = sum(e["method"] == "other" for e in events)
            unknown_scope[c.cycle_id] = sum(e["coverage"] == 0 for e in events)
        summary["cage_count_scope_event_count"] = summary.cycle_id.map(cage_records)
        summary["unrecognised_method_event_count"] = summary.cycle_id.map(unknown_methods)
        summary["zero_or_unknown_coverage_event_count"] = summary.cycle_id.map(unknown_scope)
        summaries.append(summary)
        growth = result[["cycle_id", "week_index", "date", "state_date", "temperature_c",
                         "temperature_observed", "weight_start_g", "weight_end_g",
                         "treatment_count", "treatment_coverage", "harvest_reached"]].copy()
        growth.insert(0, "locality_id", locality_id)
        growth["locality_name"] = inventory["locality_name"]
        trajectories.append(growth)
    if not summaries:
        raise ValueError("No complete active periods found")
    return pd.concat(summaries, ignore_index=True), pd.concat(trajectories, ignore_index=True)


def aggregate(summary):
    rows = []
    for subset_name, frame in [
        ("all_detected_runs", summary),
        ("excluding_isolated_1_to_3_week_episodes", summary.loc[~summary.isolated_active_episode_le_3_weeks]),
    ]:
        for (locality_id, name), group in frame.groupby(["locality_id", "locality_name"]):
            weights = group.mean_weight_at_observed_fallow_kg
            reached = group.modeled_5kg_date.notna()
            rows.append(dict(
                subset=subset_name, locality_id=locality_id, locality_name=name,
                cycles=len(group), min_duration_weeks=group.observed_cycle_length_weeks.min(),
                max_duration_weeks=group.observed_cycle_length_weeks.max(),
                min_weight_kg=weights.min(), median_weight_kg=weights.median(), max_weight_kg=weights.max(),
                reached_5kg=int(reached.sum()), not_reached_5kg=int((~reached).sum()),
                within_4_to_6kg=int(group.endpoint_within_4_to_6kg_descriptive_band.sum()),
                median_error_among_crossings_weeks=group.harvest_error_weeks.dropna().median() if reached.any() else np.nan,
                median_treatment_weight_difference_kg=group.treatment_weight_difference_kg.median(),
            ))
    return pd.DataFrame(rows)


def plots(summary, weekly, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sites = list(summary.groupby(["locality_id", "locality_name"]))
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, ((lid, name), group) in enumerate(sites):
        ordered = group.sort_values("observed_start_date")
        offsets = np.linspace(-.22, .22, len(ordered))
        for offset, c in zip(offsets, ordered.itertuples()):
            color = "tab:red" if c.isolated_active_episode_le_3_weeks else "tab:blue"
            marker = "x" if c.isolated_active_episode_le_3_weeks else "o"
            ax.scatter(c.mean_weight_at_observed_fallow_kg, i + offset, color=color, marker=marker, zorder=3)
        ax.plot([group.mean_weight_at_observed_fallow_kg.min(), group.mean_weight_at_observed_fallow_kg.max()], [i, i], color="grey", alpha=.4)
    ax.axvspan(4, 6, color="grey", alpha=.12, label="4–6 kg descriptive band (not observed weights)")
    ax.axvline(5, color="black", ls="--", label="5 kg reference")
    ax.scatter([], [], color="tab:red", marker="x", label="Isolated 1–3 week active episode")
    ax.set_yticks(range(len(sites)), [f"{name} ({lid})" for (lid, name), _ in sites])
    ax.set(xlabel="Predicted mean weight at observed fallowing (kg)", title="Current growth model: every complete active run")
    ax.invert_yaxis()
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.12), ncol=1)
    fig.tight_layout()
    fig.savefig(output / "endpoint_weights.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(int(np.ceil(len(sites) / 3)), 3, figsize=(14, 3.5 * np.ceil(len(sites) / 3)), squeeze=False)
    for ax, ((lid, name), group) in zip(axes.flat, sites):
        for c in group.itertuples():
            g = weekly.loc[weekly.locality_id.eq(lid) & weekly.cycle_id.eq(c.cycle_id)]
            line, = ax.plot([0, *(g.week_index + 1)], [c.assumed_initial_weight_g / 1000, *(g.weight_end_g / 1000)], label=str(c.observed_start_date.year))
            ax.scatter(c.observed_cycle_length_weeks, c.mean_weight_at_observed_fallow_kg, marker="x", color=line.get_color())
        ax.axhline(5, color="black", ls="--", lw=.8)
        ax.set(title=f"{name} ({lid})", xlabel="Weeks from first active report", ylabel="Mean weight (kg)", ylim=(0, max(6, summary.mean_weight_at_observed_fallow_kg.max() * 1.05)))
        ax.legend(fontsize=7, ncol=3)
    for ax in list(axes.flat)[len(sites):]:
        ax.set_visible(False)
    fig.suptitle("Shared biology and 150 g start; × = observed fallowing; dashed = 5 kg", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(output / "growth_by_locality.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 6))
    for i, ((lid, name), group) in enumerate(sites):
        reached = group.loc[group.modeled_5kg_date.notna()]
        durations = (reached.modeled_5kg_date - reached.observed_start_date).dt.days / 7
        ax.scatter(reached.observed_cycle_length_weeks, durations, label=f"{name}: {len(reached)}/{len(group)} reached", color=f"C{i}")
    limit = max(10, summary.observed_cycle_length_weeks.max() * 1.05)
    ax.plot([0, limit], [0, limit], color="black", ls="--")
    ax.set(xlim=(0, limit), ylim=(0, limit), xlabel="Observed active duration (weeks)", ylabel="Modeled weeks to 5 kg", title=f"Crossings only: {summary.modeled_5kg_date.notna().sum()}/{len(summary)} runs\nUnreached runs are omitted here, not zero-error observations")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(output / "timing_crossings.png", dpi=180)
    plt.close(fig)


def write_report(summary, groups, output):
    regular = summary.loc[~summary.isolated_active_episode_le_3_weeks]
    table = groups.loc[groups.subset.eq("excluding_isolated_1_to_3_week_episodes")]
    lines = [
        "# Current growth-model plausibility across localities", "",
        "## Scope and assumptions", "",
        "This is a conditional consistency check against fallowing, not direct validation of fish growth. "
        "All sites use the unchanged TGC 2.5, 14 C cap, 150 g initial weight, treatment penalties and "
        "eight-cage treatment-coverage assumption. The same model runs through every last active week "
        "without harvest/constraint stopping. No coefficients are fitted to these outcomes.", "",
        "Eight cages are a declared reference scenario, not a claim about each site's infrastructure. "
        "The shared full engine is reused, but biomass, fish counts and MAB are deliberately absent "
        "from this growth-only report because local stocking and geometry are unknown. This does not "
        "fill in or change config/locality_setups.json.", "",
        "A second diagnostic run removes treatment records to show the contribution of existing "
        "treatment penalties. It is an ablation, not a new biological default or causal effect estimate.", "",
        "## Results", "",
        f"- {summary.locality_id.nunique()} sites; {len(summary)} complete fallow-bracketed active runs.",
        f"- {int(summary.isolated_active_episode_le_3_weeks.sum())} isolated 1–3 week episodes remain in all-run outputs. "
        f"The sensitivity table below omits only these episodes, leaving {len(regular)} runs; the remaining runs are not verified cohorts.",
        f"- All runs: {int(summary.modeled_5kg_date.notna().sum())}/{len(summary)} reach 5 kg by fallowing; "
        f"{int(summary.endpoint_within_4_to_6kg_descriptive_band.sum())}/{len(summary)} end within 4–6 kg.",
        f"- Excluding isolated episodes: {int(regular.modeled_5kg_date.notna().sum())}/{len(regular)} reach 5 kg; "
        f"{int(regular.endpoint_within_4_to_6kg_descriptive_band.sum())}/{len(regular)} end within 4–6 kg.",
        "- The 4–6 kg band is an analyst-selected description around the existing 5 kg reference, "
        "not a literature-derived acceptance criterion or observed harvest-weight range.", "",
        "| Locality | Runs | Duration (weeks) | Weight at fallow: min / median / max (kg) | Reached 5 kg | Within 4–6 kg |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in table.itertuples():
        lines.append(f"| {r.locality_name} ({r.locality_id}) | {r.cycles} | {r.min_duration_weeks:g}–{r.max_duration_weeks:g} | {r.min_weight_kg:.2f} / {r.median_weight_kg:.2f} / {r.max_weight_kg:.2f} | {r.reached_5kg}/{r.cycles} | {r.within_4_to_6kg}/{r.cycles} |")
    lines += ["", "## Assessment", "",
        "The current model gives production-scale endpoint weights for several localities, "
        "but the shared 150 g-to-5 kg interpretation is not consistently compatible with the "
        "observed active periods. It is a useful benchmark, not an established transferable predictor.", "",
        "Mortensnes has low predictions even in its 60–61 week runs (about 1.57–1.86 kg); "
        "removing treatment penalties only raises these to about 1.64–1.93 kg. Excessive modeled "
        "treatment losses therefore do not explain that discrepancy. Hestholmen spans about "
        "2.33–9.65 kg, so one blanket increase in growth would worsen the already high endpoints. "
        "Stocking/transfer/harvest interpretation and temperature response need to be investigated "
        "separately; endpoint agreement cannot identify which assumption is wrong.", "",
        "Prioritise checking whether each active run represents a full grow-out cohort, "
        "especially the shorter northern periods. Then compare a literature-specified temperature "
        "response against this fixed benchmark. Adding high-temperature suppression alone cannot "
        "resolve low predictions at cold sites. Do not calibrate a universal growth increase from "
        "these timing mismatches.", "",
        "## Diagnostic checks", "",
        f"- Total treatment records parsed: {int(summary.treatment_event_count.sum())}; "
        f"{int(summary.cage_count_scope_event_count.sum())} explicitly mention cage counts, "
        f"{int(summary.unrecognised_method_event_count.sum())} have unrecognised methods, "
        f"{int(summary.zero_or_unknown_coverage_event_count.sum())} have zero/unknown coverage.",
        f"- Across the {len(regular)} non-isolated runs, removing treatment penalties increases endpoint "
        f"weight by a median {regular.treatment_weight_difference_kg.median():.3f} kg "
        f"(maximum {regular.treatment_weight_difference_kg.max():.3f} kg).",
        f"- {int(summary.observed_weeks_above_14c.sum())} observed active weeks exceed the 14 C cap; "
        f"{int(summary.observed_weeks_at_or_above_18c.sum())} are at least 18 C. "
        "The current model flattens temperature effects there; it does not model heat suppression.",
        f"- {int(summary.temperature_imputed_weeks.sum())} replay weeks use interpolated temperatures.", "",
        "## Interpretation limits", "",
        "A prediction close to 5 kg at fallowing is compatible with the assumed production history. "
        "It is not proof of the growth curve. Low endpoints can arise from stocking larger fish, "
        "transfers, early harvest or lower modeled growth. High endpoints can arise from partial "
        "harvests, different cohort timing or higher modeled growth. These data cannot distinguish "
        "the explanations. Do not tune a separate TGC/stocking weight to each endpoint.", "",
        "The Hestholmen 2024 large-post-smolt cohort documented in the study protocol is not a "
        "complete fallow-bracketed cycle in the present export. Other complete cycles may still "
        "have differing stocking strategies. Mortensnes' short cycles remain in the non-isolated "
        "subset and should not be assumed to represent 150 g-to-market grow-out.", "",
        "Every reported threshold date is a weekly end boundary. Unreached dates and timing errors "
        "stay missing: there is no extrapolation through fallowing. Timing-error summaries among "
        "crossings alone are selection-biased, so endpoint weights and unreached counts are primary.", "",
        "Files: site_summary.csv and growth_by_locality.png are primary; details/ contains cycle_results.csv (all runs), weekly_growth.csv, "
        "benchmark_config.json, endpoint_weights.png and timing_crossings.png. "
        "Run `python run_growth_plausibility.py` to reproduce.",
    ]
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    from aquaculture_model.outputs import GROWTH, organise_output
    output = ROOT / GROWTH
    output.mkdir(parents=True, exist_ok=True)
    summary, weekly = analyse(ROOT / "data" / "lusekoordinering")
    groups = aggregate(summary)
    summary.to_csv(output / "cycle_results.csv", index=False)
    weekly.to_csv(output / "weekly_growth.csv", index=False)
    groups.to_csv(output / "site_summary.csv", index=False)
    (output / "benchmark_config.json").write_text(json.dumps(asdict(ModelConfig()), indent=2) + "\n")
    plots(summary, weekly, output)
    write_report(summary, groups, output)
    organise_output(output, "growth")
    print(groups.loc[groups.subset.eq("excluding_isolated_1_to_3_week_episodes")].to_string(index=False))


if __name__ == "__main__":
    main()
