from pathlib import Path
import sys

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from naveide_model import ModelConfig
from naveide_model.model import (
    detect_cycles,
    load_site_data,
    run_multiple_cycles,
)

DATA = ROOT / "data" / "naveide_timeseries.csv"
OUTPUT = ROOT / "outputs"
OUTPUT.mkdir(exist_ok=True)

cfg = ModelConfig()
site = load_site_data(DATA, cfg.locality_id)
cycles = detect_cycles(site)
results, cycle_summary = run_multiple_cycles(site, cfg, complete_only=True)

results.to_csv(OUTPUT / "simulation_results_all_cycles.csv", index=False)
cycle_summary.to_csv(OUTPUT / "cycle_summary.csv", index=False)

print("\n--- Naveide conventional model v0.2: multiple observed cycles ---")
print(cycle_summary.to_string(index=False))

# Observed fallowing windows, directly from reported is_fallow=True weeks.
fallow_runs = []
in_run = False
start = None
last = None
for _, row in site.sort_values("date").iterrows():
    if row["is_fallow_clean"] is True:
        if not in_run:
            start = row["date"]
            in_run = True
        last = row["date"]
    elif in_run:
        fallow_runs.append((start, last + pd.Timedelta(days=7)))
        in_run = False
if in_run:
    fallow_runs.append((start, last + pd.Timedelta(days=7)))

# Plot 1: mean fish weight across all complete observed cycles.
fig, ax = plt.subplots(figsize=(13, 6))
for cycle_id, grp in results.groupby("cycle_id"):
    ax.plot(grp["date"], grp["weight_end_g"] / 1000, label=f"Cycle {cycle_id}")
for a, b in fallow_runs:
    ax.axvspan(a, b, alpha=0.12)
ax.axhline(cfg.harvest_weight_g / 1000, linestyle="--", linewidth=1, label="5 kg harvest target")
ax.set_title("Naveide: simulated mean fish weight across observed production cycles")
ax.set_xlabel("Date")
ax.set_ylabel("Mean fish weight (kg)")
ax.legend(ncol=2, fontsize=8)
fig.tight_layout()
fig.savefig(OUTPUT / "weight_all_cycles_with_fallow.png", dpi=180)
plt.close(fig)

# Plot 2: biomass across all complete observed cycles.
fig, ax = plt.subplots(figsize=(13, 6))
for cycle_id, grp in results.groupby("cycle_id"):
    ax.plot(grp["date"], grp["biomass_end_t"], label=f"Cycle {cycle_id}")
for a, b in fallow_runs:
    ax.axvspan(a, b, alpha=0.12)
ax.axhline(cfg.site_mab_kg / 1000, linestyle="--", linewidth=1, label="Site MAB")
ax.set_title("Naveide: simulated biomass across observed production cycles")
ax.set_xlabel("Date")
ax.set_ylabel("Biomass (tonnes)")
ax.legend(ncol=2, fontsize=8)
fig.tight_layout()
fig.savefig(OUTPUT / "biomass_all_cycles_with_fallow.png", dpi=180)
plt.close(fig)

# Plot 3: modelled 5 kg date vs observed start of fallowing.
summary_plot = cycle_summary.dropna(subset=["observed_fallow_start"]).copy()
if not summary_plot.empty:
    fig, ax = plt.subplots(figsize=(11, 5))
    x = range(len(summary_plot))
    labels = [f"{d.year}" for d in pd.to_datetime(summary_plot["cycle_start"])]
    model_dates = pd.to_datetime(summary_plot["model_stop_date"])
    fallow_dates = pd.to_datetime(summary_plot["observed_fallow_start"])
    base = pd.to_datetime(summary_plot["cycle_start"])
    model_weeks = (model_dates - base).dt.days / 7
    fallow_weeks = (fallow_dates - base).dt.days / 7
    ax.scatter(x, model_weeks, label="Model stop / 5 kg or constraint")
    ax.scatter(x, fallow_weeks, label="Observed fallowing starts")
    for i in x:
        ax.plot([i, i], [model_weeks.iloc[i], fallow_weeks.iloc[i]], linewidth=1)
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("Weeks from observed cycle start")
    ax.set_xlabel("Production cycle start year")
    ax.set_title("Model timing versus observed fallowing")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT / "model_vs_observed_fallow.png", dpi=180)
    plt.close(fig)
