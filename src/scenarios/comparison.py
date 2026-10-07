"""Reports of conditional, unharvested biological outcomes; no costs."""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ORDER = ["conventional_matched", "submerged", "semi_closed"]
LABELS = ["Conventional, 1-15 m", "Submerged, 15-30 m", "Semi-closed, 35 m intake"]
COLORS = ["black", "tab:blue", "tab:green"]


def differences(summary):
    reference = summary.loc[summary.scenario_id.eq("conventional_matched")].set_index("cycle_id")
    result = summary.copy()
    for column in ["mean_weight_at_observed_fallow_kg", "final_fish_count", "survival_percent",
                   "biomass_at_observed_fallow_kg", "cumulative_feed_kg", "cumulative_treatment_deaths"]:
        result["delta_"+column] = result[column] - result.cycle_id.map(reference[column])
    return result


def plot_comparison(weekly, summary, cfg, output):
    cycles = sorted(summary.cycle_id.unique())
    fig, axes = plt.subplots(len(cycles), 3, figsize=(16, 4*len(cycles)), squeeze=False)
    for i, cycle_id in enumerate(cycles):
        for scenario, label, color in zip(ORDER, LABELS, COLORS):
            g = weekly.loc[weekly.cycle_id.eq(cycle_id)&weekly.scenario_id.eq(scenario)]
            line_style = "--" if scenario == "conventional_matched" else "-"
            axes[i,0].plot(g.state_date, g.weight_end_g/1000, color=color,label=label,linestyle=line_style)
            axes[i,1].plot(g.state_date, g.biomass_end_kg/1000, color=color,linestyle=line_style)
            axes[i,2].plot(g.state_date, g.fish_end/1000, color=color,linestyle=line_style)
        axes[i,0].axhline(cfg.harvest_weight_g/1000,color="grey",ls="--")
        axes[i,1].axhline(cfg.site_mab_kg/1000,color="red",ls="--",label="MAB")
        for j,ylabel in enumerate(["Mean weight (kg)","Unharvested biomass (t)","Surviving fish (thousands)"]):
            axes[i,j].set(title=f"Cycle {cycle_id}",ylabel=ylabel)
            axes[i,j].tick_params(axis="x",rotation=30)
            fallow = summary.loc[summary.cycle_id.eq(cycle_id),"observed_fallow_start"].iloc[0]
            axes[i,j].axvline(fallow,color="grey",ls=":")
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc="upper center",bbox_to_anchor=(.5,.96),ncol=3,fontsize=9)
    fig.suptitle("Conditional strategy comparison: 60 m site requirement unverified; dotted lines = fallowing",y=.995)
    fig.tight_layout(rect=(0,0,1,.87))
    fig.savefig(output/"performance_comparison.png",dpi=160,bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(len(cycles),2,figsize=(14,4*len(cycles)),squeeze=False)
    for i,cycle_id in enumerate(cycles):
        for scenario,label,color in zip(ORDER,LABELS,COLORS):
            g=weekly.loc[weekly.cycle_id.eq(cycle_id)&weekly.scenario_id.eq(scenario)]
            line_style = "--" if scenario == "conventional_matched" else "-"
            axes[i,0].plot(g.state_date,g.treatment_deaths,color=color,label=label,alpha=.8,linestyle=line_style)
            axes[i,1].plot(g.state_date,g.cumulative_treatment_deaths,color=color,linestyle=line_style)
        axes[i,0].set(title=f"Cycle {cycle_id}: deaths in treatment week",ylabel="Treatment deaths (fish/week)")
        axes[i,1].set(title=f"Cycle {cycle_id}: accumulated treatment deaths",ylabel="Fish")
        for ax in axes[i]: ax.tick_params(axis="x",rotation=30)
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc="upper center",ncol=2,fontsize=9)
    fig.tight_layout(rect=(0,0,1,.91))
    fig.savefig(output/"treatment_mortality.png",dpi=160)
    plt.close(fig)

    fig,axes=plt.subplots(len(cycles),1,figsize=(12,3*len(cycles)),squeeze=False)
    for i,cycle_id in enumerate(cycles):
        for scenario,label,color in zip(ORDER,LABELS,COLORS):
            g=weekly.loc[weekly.cycle_id.eq(cycle_id)&weekly.scenario_id.eq(scenario)]
            line_style = "--" if scenario == "conventional_matched" else "-"
            axes[i,0].plot(g.date,g.temperature_c,color=color,label=label,linestyle=line_style)
        axes[i,0].axhline(cfg.temperature_cap_c,color="red",ls="--",label="Growth cap")
        axes[i,0].set(title=f"Cycle {cycle_id}: weekly exposure temperatures",ylabel="Degrees C")
    axes[0,0].legend(fontsize=8,ncol=2)
    fig.tight_layout()
    fig.savefig(output/"temperature_comparison.png",dpi=160)
    plt.close(fig)


def write_report(summary, exclusions, output):
    lines=["# Naveide full-cycle technology comparison", "",
        f"Shared setup: {int(summary.initial_fish.iloc[0]):,} fish in {int(summary.cages.iloc[0])} cages.",
        "Conditional unharvested trajectories. Identical initial fish, weight, TGC, FCR and MAB. Background mortality is assumed 2% for semi-closed versus 10% for the others, over 78 weeks. Semi-closed uses 60,000 m3/cage and a 45 kg/m3 density ceiling; others retain 60,806 m3 and 25 kg/m3.",
        "The 1-15 m conventional and 15-30 m submerged uniform exposure bands are provisional scenario choices, not verified fish distributions or cage geometry.",
        "Air access and adequate oxygen are assumed. The 60 m installation requirement is unverified at Naveide; results do not establish feasibility.",
        "No costs, lice population dynamics or parameter sensitivity analysis are included.", "",
        "| Cycle | Scenario | Weight at fallow (kg) | Survival (%) | Treatment deaths | Biomass (t) | Feed (t) | 5 kg date | First MAB exceedance | Removed episodes |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---:|"]
    def date(value): return value.strftime("%Y-%m-%d") if pd.notna(value) else "Not reached"
    for c in summary.itertuples():
        lines.append(f"| {c.cycle_id} | {c.scenario_id} | {c.mean_weight_at_observed_fallow_kg:.3f} | {c.survival_percent:.2f} | {c.cumulative_treatment_deaths:,.0f} | {c.biomass_at_observed_fallow_kg/1000:,.1f} | {c.cumulative_feed_kg/1000:,.1f} | {date(c.modeled_5kg_date)} | {date(c.first_MAB_violation_date)} | {c.removed_episodes} |")
    lines += ["", "Submerged drops eligible weekly episodes 1,3,5,... and retains 2,4,6,...; numbering restarts each cycle.",
        "Each same-week group is removed intact. With an odd episode count, slightly more than half are removed. Event-record reduction can differ from episode reduction.",
        "The 50% assumption comes from an interview, not a universal literature estimate. Eligibility of known mechanical/thermal/bath records as lice treatments is an explicit export-context assumption; indication is not independently verified. Unknown/mixed-indication episodes are retained.",
        "Removed episodes lose fasting, next-week TGC effects and treatment mortality together. Retained episodes use unchanged coverage and coefficients.",
        "Conventional, submerged and full-cycle semi-closed use the same PreventLice source. Semi-closed assumes a 35 m intake, perfect mixing and removes every eligible lice episode; uncertain/non-lice records remain. No transfer, biological bonus or increased stocking is introduced.",
        "Growth and survival benefits can bring MAB forward. Biomass after a violation is diagnostic and is not an achievable harvest forecast. No partial harvesting is simulated.",
        "Unreached 5 kg dates are not extrapolated beyond observed fallowing. No averaged threshold date is invented.",
        "", "## Coverage and provenance", "",
        "Every selected day/depth is required; there is no interpolation or extrapolation. Weekly temperature is the mean of daily uniform-depth means, then the existing growth cap is applied by the engine.",
        "PreventLice is a model-derived environmental source, not observed fish exposure. Its exact export provenance and reference depth mapping need confirmation.",
        "Only complete cycles covered by every scenario are compared. Excluded cycle/scenario pairs are recorded in excluded_cycles.csv.",
        "See ../../../../docs/assumptions/submerged.md and semi_closed.md for evidence and limitations.",
        "", "## Outputs", "",
        "Primary files: performance_comparison.png, cycle_summary.csv, REPORT.md and run_manifest.json. Supporting plots, weekly results, deltas, treatment audit and excluded cycles are in details/.",
        "Rerunning python run_strategy_comparison.py overwrites these same named files in this folder; run_manifest.json records status, timestamp, configurations and source hashes."]
    (output/"REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
