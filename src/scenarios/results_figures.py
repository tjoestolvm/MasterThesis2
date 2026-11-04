"""Thesis figures across all complete cycles (Chapter 6 results); plotting only, no model logic.

Strategies are compared with conventional production. The six alternatives are shown in three
groups (figures.GROUPS); staged strategies with 2 kg transfer are drawn dashed or with open markers.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from .figures import STYLE, STRATEGIES, GROUPS, ALTERNATIVES, WIDTH, INK, MUTED, DASHED, line


def gaps(summary, value="lcop_nok_per_kg_round"):
    """Per cycle (key): each alternative's value minus conventional."""
    wide = summary.pivot_table(index="key", columns="scenario_id", values=value)
    return wide[ALTERNATIVES].sub(wide["conventional"], axis=0)


def _rows():
    """y position of each alternative, with a gap between groups."""
    y, rows = 0.0, {}
    for ids in GROUPS.values():
        for sid in ids:
            rows[sid] = y
            y += 1
        y += .5
    return rows


def _dots(ax, x, y, sid, **kw):
    """Cycle dots in the strategy's colour; open markers for dashed (2 kg) strategies."""
    _, colour, dash = STRATEGIES[sid]
    face = "none" if dash == DASHED else colour
    ax.plot(x, y, "o", color=colour, mfc=face, ms=3.2, alpha=.75, mew=.8, **kw)


def strip(ax, values, labels=True):
    """One dot per cycle per alternative, with the median as a black bar."""
    rows = _rows()
    for sid, y0 in rows.items():
        x = values[sid].dropna().to_numpy()
        _dots(ax, x, y0 + (np.arange(len(x)) % 7 - 3) * 0.05, sid)
        ax.plot([np.median(x)] * 2, [y0 - .3, y0 + .3], color=INK, lw=1.4)
    ax.axvline(0, color=MUTED, lw=.8, ls=":")
    ax.set_yticks(list(rows.values()), [STRATEGIES[s][0] for s in rows])
    ax.tick_params(axis="y", labelleft=labels)
    ax.set_ylim(max(rows.values()) + .5, -.5)
    ax.grid(axis="y", visible=False)


def example_cycle(weekly, path):
    """One cycle: temperature by depth, mean weight per group against conventional, treatment weeks."""
    with plt.rc_context(STYLE):
        fig = plt.figure(figsize=(WIDTH, 6.2))
        grid = fig.add_gridspec(3, 3, height_ratios=[1, 1.1, 1])
        top = fig.add_subplot(grid[0, :])
        weight = [fig.add_subplot(grid[1, i]) for i in range(3)]
        bottom = fig.add_subplot(grid[2, :], sharex=top)
        def series(sid):
            g = weekly[weekly.scenario_id.eq(sid)].sort_values("date")
            return pd.to_datetime(g.date), g
        for sid, name in (("conventional", "1–15 m"), ("submerged", "15–30 m"), ("semi_closed", "35 m intake")):
            d, g = series(sid)
            top.plot(d, g.temperature_c, **line(sid, label=name, lw=1.3, color=STRATEGIES[sid][1]))
        top.set_ylabel("Temperature (°C)")
        top.legend(loc="upper left", ncol=3)
        for ax, (title, ids) in zip(weight, GROUPS.items()):
            for sid in ["conventional", *ids]:
                d, g = series(sid)
                ax.plot(d, g.weight_end_g / 1000, **line(sid, lw=1.3))
            ax.axhline(5, color=MUTED, lw=.8, ls=":")
            ax.set_title(title, fontsize=8)
            ax.legend(loc="upper left", fontsize=6.5)
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
        weight[0].set_ylabel("Mean weight (kg)")
        rows = list(STRATEGIES)
        for sid in rows:
            d, g = series(sid)
            treated = d[g.treatment_count.gt(0).to_numpy()]
            bottom.plot(treated, [len(rows) - 1 - rows.index(sid)] * len(treated), "|",
                        color=STRATEGIES[sid][1], ms=8, mew=1.5)
        bottom.set_yticks(range(len(rows)), [STRATEGIES[s][0] for s in reversed(rows)])
        bottom.set_ylim(-.6, len(rows) - .4)
        bottom.grid(axis="y", visible=False)
        bottom.set_title("Weeks with treatment", loc="left", fontsize=8.5, color=INK)
        bottom.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
        bottom.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        plt.setp(top.get_xticklabels(), visible=False)
        fig.tight_layout()
        save(fig, path)


def biological_differences(summary, path):
    """Treatment weeks, days to harvest and mortality relative to conventional, one dot per cycle."""
    s = summary.assign(mortality=summary.background_deaths_percent + summary.treatment_deaths_percent)
    panels = [("treatment_weeks", "Treatment weeks"), ("days_to_harvest", "Days to harvest"),
              ("mortality", "Mortality (%-points)")]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 3.0), sharey=True)
        for i, (ax, (column, label)) in enumerate(zip(axes, panels)):
            strip(ax, gaps(s, column), labels=i == 0)
            ax.set_xlabel(label + "\nminus conventional")
        fig.tight_layout()
        save(fig, path)


def gap_by_cycle(summary, path):
    """Cost gap to conventional, one dot per cycle."""
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
        strip(ax, gaps(summary))
        ax.set_xlabel("Cost minus conventional (NOK per kg round weight)")
        fig.tight_layout()
        save(fig, path)


def treatment_burden(summary):
    """Weeks with treatment per year of the conventional cycle, per cycle (key)."""
    conv = summary[summary.scenario_id.eq("conventional")].set_index("key")
    return conv.treatment_weeks / conv.days_to_harvest * 365


def gap_against_burden(summary, path):
    """Cost gap to conventional against the cycle's treatment burden, one panel per group."""
    gap, burden = gaps(summary), treatment_burden(summary)
    x = np.array([0, burden.max()])
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.7), sharey=True)
        for ax, (title, ids) in zip(axes, GROUPS.items()):
            for sid in ids:
                _dots(ax, burden.loc[gap.index], gap[sid], sid, label=STRATEGIES[sid][0])
                slope, intercept = np.polyfit(burden.loc[gap.index], gap[sid], 1)
                ax.plot(x, intercept + slope * x, **line(sid, label=None, lw=1.2))
            ax.axhline(0, color=MUTED, lw=.8, ls=":")
            ax.set_title(title, fontsize=8)
            ax.set_xlabel("Treatment weeks per year\n(conventional)")
            ax.legend(loc="upper right", fontsize=6.5)
        axes[0].set_ylabel("Cost minus conventional\n(NOK per kg round weight)")
        fig.tight_layout()
        save(fig, path)


def breakeven_against_sites(breakeven, national, path):
    """Treatment burden at Norwegian sites, with each alternative's break-even burden across cycles.

    A cycle without break-even within 30 weeks counts as above 30; censored cycles (conventional
    or the strategy no longer reaches harvest before a break-even is found) are left out.
    """
    rows = _rows()
    with plt.rc_context(STYLE):
        fig, (top, bottom) = plt.subplots(2, 1, figsize=(WIDTH, 4.4), sharex=True,
                                          gridspec_kw=dict(height_ratios=[1, 1.1]))
        top.hist(national.clip(upper=30), bins=np.arange(0, 31, 1), color="#c9c7c0", edgecolor="white", lw=.5)
        top.set_ylabel("Site-years")
        top.set_title("Conventional site-years 2024–2025", loc="left", fontsize=8.5, color=INK)
        for sid, y in rows.items():
            g = breakeven.loc[breakeven.scenario_id.eq(sid) & breakeven.censored_from.isna()]
            b = g.breakeven_weeks_per_year.fillna(np.inf)
            lo, mid, hi = (b.quantile(q, interpolation="nearest") for q in (.1, .5, .9))
            colour = STRATEGIES[sid][1]
            bottom.plot([min(lo, 30), min(hi, 30)], [y, y], color=colour, lw=4, alpha=.35, solid_capstyle="butt")
            if np.isfinite(mid):
                _dots(bottom, [mid], [y], sid)
            else:
                bottom.text(29.7, y, "median above 30", color=MUTED, ha="right", va="center", fontsize=7)
        bottom.set_yticks(list(rows.values()), [STRATEGIES[s][0] for s in rows])
        bottom.set_ylim(max(rows.values()) + .5, -.5)
        bottom.grid(axis="y", visible=False)
        bottom.set_title("Break-even burden across cycles (median, 10th–90th percentile)", loc="left",
                         fontsize=8.5, color=INK)
        bottom.set_xlim(0, 30)
        bottom.set_xlabel("Treatment weeks per year")
        fig.tight_layout()
        save(fig, path)


def breakeven_example(data, key, path):
    """Cost per kg against synthetic treatment weeks per year for one cycle, one panel per group."""
    g = data[data.key.eq(key)].sort_values("burden")
    conv = g[g.scenario_id.eq("conventional")]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, len(GROUPS), figsize=(WIDTH, 2.6), sharey=True)
        for ax, (title, ids) in zip(axes, GROUPS.items()):
            ax.plot(conv.burden, conv.lcop_nok_per_kg_round, **line("conventional"))
            for sid in ids:
                s = g[g.scenario_id.eq(sid)]
                ax.plot(s.burden, s.lcop_nok_per_kg_round, **line(sid))
            ax.set_title(title, fontsize=8)
            ax.set_xlim(0, 30)
            ax.set_xlabel("Treatment weeks per year")
            ax.legend(loc="upper left", fontsize=6.5)
        axes[0].set_ylabel("Production cost (NOK per kg round weight)")
        fig.tight_layout()
        save(fig, path)


def map_of_cycles(summary, positions, path):
    """Cycles by position, coloured by the submerged cost gap to conventional."""
    gap = gaps(summary)["submerged"].rename("gap")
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
        bar.set_label("Submerged minus conventional\n(NOK per kg round weight)", fontsize=7.5)
        bar.ax.tick_params(labelsize=7)
        fig.tight_layout()
        save(fig, path)


def save(fig, path):
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)
