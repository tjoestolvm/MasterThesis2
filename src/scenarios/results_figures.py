"""Thesis figures across all complete cycles (Chapter 6 results); plotting only, no model logic."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from .figures import STYLE, STRATEGIES, WIDTH, INK, MUTED, GRID

ALTERNATIVES = ["submerged", "semi_closed", "semi_closed_to_open"]


def _strip(ax, values, label_positions):
    """One dot per cycle per alternative, with the median as a black bar."""
    for i, sid in enumerate(ALTERNATIVES):
        x = values[sid].dropna().to_numpy()
        y = i + (np.arange(len(x)) % 7 - 3) * 0.05
        ax.plot(x, y, "o", color=STRATEGIES[sid][1], ms=3.2, alpha=.75, mec="none")
        ax.plot([np.median(x)] * 2, [i - .3, i + .3], color=INK, lw=1.4)
    ax.axvline(0, color=MUTED, lw=.8, ls=":")
    ax.set_yticks(range(len(ALTERNATIVES)))
    if label_positions:
        ax.set_yticklabels([STRATEGIES[s][0] for s in ALTERNATIVES])
    ax.set_ylim(len(ALTERNATIVES) - .5, -.5)


def example_cycle(weekly, path, title=None):
    """Temperature, mean weight and treatment weeks per strategy over one cycle."""
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(3, 1, figsize=(WIDTH, 5.4), sharex=True,
                                 gridspec_kw=dict(height_ratios=[1, 1, .7]))
        rows = list(STRATEGIES)
        for sid, (label, color, style) in STRATEGIES.items():
            g = weekly[weekly.scenario_id.eq(sid)].sort_values("date")
            d = pd.to_datetime(g.date)
            axes[0].plot(d, g.temperature_c, color=color, ls=style, lw=1.3, label=label)
            axes[1].plot(d, g.weight_end_g / 1000, color=color, ls=style, lw=1.3)
            treated = g[g.treatment_count.gt(0)]
            y = len(rows) - 1 - rows.index(sid)
            axes[2].plot(pd.to_datetime(treated.date), [y] * len(treated), "|", color=color, ms=9, mew=1.6)
        axes[0].set_ylabel("Temperature (°C)")
        axes[1].set_ylabel("Mean weight (kg)")
        axes[1].axhline(5, color=MUTED, lw=.8, ls=":")
        axes[2].set_yticks(range(len(rows)), [STRATEGIES[s][0] for s in reversed(rows)])
        axes[2].set_ylim(-.6, len(rows) - .4)
        axes[2].grid(axis="y", visible=False)
        axes[2].set_title("Weeks with treatment", loc="left", fontsize=8.5, color=INK)
        axes[2].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
        axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        axes[0].legend(loc="upper center", bbox_to_anchor=(.5, 1.28), ncol=4)
        if title:
            fig.suptitle(title, y=1.04, fontsize=9)
        fig.align_ylabels(axes)
        fig.tight_layout()
        _save(fig, path)


def biological_differences(summary, path):
    """Treatment weeks, days to harvest and mortality relative to conventional, one dot per cycle."""
    s = summary.assign(mortality=summary.background_deaths_percent + summary.treatment_deaths_percent)
    panels = [("retained_treatment_weeks", "Treatment weeks"), ("days_to_final_harvest", "Days to harvest"),
              ("mortality", "Mortality (%-points)")]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.4), sharey=True)
        for i, (ax, (column, label)) in enumerate(zip(axes, panels)):
            wide = s.pivot_table(index="key", columns="scenario_id", values=column)
            _strip(ax, wide[ALTERNATIVES].sub(wide["conventional_matched"], axis=0), i == 0)
            ax.set_xlabel(label + "\nminus conventional")
        fig.tight_layout()
        _save(fig, path)


def gap_against_burden(summary, path):
    """Cost gap to conventional against the cycle's treatment burden under conventional production."""
    lcop = summary.pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_gutted")
    conv = summary[summary.scenario_id.eq("conventional_matched")].set_index("key")
    burden = conv.retained_treatment_weeks / conv.days_to_final_harvest * 365
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.5))
        for ax, sid in zip(axes, ALTERNATIVES):
            gap = lcop[sid] - lcop["conventional_matched"]
            ax.plot(burden.loc[gap.index], gap, "o", color=STRATEGIES[sid][1], ms=3.2, alpha=.75, mec="none")
            slope, intercept = np.polyfit(burden.loc[gap.index], gap, 1)
            x = np.array([0, burden.max()])
            ax.plot(x, intercept + slope * x, color=INK, lw=1)
            ax.axhline(0, color=MUTED, lw=.8, ls=":")
            ax.set_title(STRATEGIES[sid][0])
            ax.set_xlabel("Treatment weeks per year\n(conventional)")
        axes[0].set_ylabel("Cost minus conventional\n(NOK per kg gutted)")
        fig.tight_layout()
        _save(fig, path)


def breakeven_against_sites(breakeven, national, path):
    """Distribution of treatment burden at Norwegian sites with the submerged break-even burdens."""
    sub = breakeven[breakeven.scenario_id.eq("submerged")].breakeven_weeks_per_year.dropna()
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
        ax.hist(national.clip(upper=30), bins=np.arange(0, 31, 1), color="#c9c7c0", edgecolor="white", lw=.5)
        ax.axvspan(sub.quantile(.1), sub.quantile(.9), color=STRATEGIES["submerged"][1], alpha=.15, lw=0)
        ax.axvline(sub.median(), color=STRATEGIES["submerged"][1], lw=1.6)
        top = ax.get_ylim()[1]
        ax.text(sub.median() + .3, top * .92, "Submerged break-even\n(median, 10th–90th percentile)",
                color=STRATEGIES["submerged"][1], va="top", fontsize=7.5)
        ax.text(29.7, top * .92, "Semi-closed and semi-closed → open:\nno break-even within 30 weeks",
                color=MUTED, ha="right", va="top", fontsize=7.5)
        ax.set_xlim(0, 30)
        ax.set_xlabel("Treatment weeks per year (conventional site-years 2024–2025)")
        ax.set_ylabel("Site-years")
        fig.tight_layout()
        _save(fig, path)


def map_of_cycles(summary, positions, path):
    """Cycles by position, coloured by the submerged cost gap to conventional."""
    lcop = summary.pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_gutted")
    gap = (lcop["submerged"] - lcop["conventional_matched"]).rename("gap")
    site = summary.drop_duplicates("key").set_index("key").locality_id
    d = pd.DataFrame({"gap": gap, "site": site}).join(positions, on="site").dropna()
    limit = float(np.ceil(d.gap.abs().max()))
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(3.6, 4.6))
        points = ax.scatter(d.lon, d.lat, c=d.gap, cmap="RdBu_r", vmin=-limit, vmax=limit, s=16,
                            edgecolors=MUTED, linewidths=.3)
        ax.set_aspect(1 / np.cos(np.deg2rad(65)))
        ax.set_xlabel("Longitude (°E)")
        ax.set_ylabel("Latitude (°N)")
        bar = fig.colorbar(points, ax=ax, shrink=.7, pad=.02)
        bar.set_label("Submerged minus conventional\n(NOK per kg gutted)", fontsize=7.5)
        bar.ax.tick_params(labelsize=7)
        fig.tight_layout()
        _save(fig, path)


def _save(fig, path):
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)
