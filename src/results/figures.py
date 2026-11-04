"""Figures for the results chapter; plotting only, no model logic. One point = one site unless stated.

Strategy colours and labels come from style.py: open net black, submerged blue, semi-closed green;
2 kg transfer dashed or with open markers.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import ListedColormap, TwoSlopeNorm
from .style import STYLE, STRATEGIES, GROUPS, ALTERNATIVES, WIDTH, INK, MUTED, DASHED, OPEN, SUBMERGED, CLOSED, line
from .sites import SINGLE

SYSTEM_COLOUR = {"conventional": "#b9b7b1", "submerged": SUBMERGED, "semi_closed": CLOSED}
SYSTEM_LABEL = {"conventional": "Conventional", "submerged": "Submerged", "semi_closed": "Semi-closed"}
BURDEN_BINS, BURDEN_LABELS = [-.1, 4, 8, np.inf], ["< 4", "4–8", "> 8"]
TEMP_BINS, TEMP_LABELS = [0, 8.5, 10, np.inf], ["< 8.5", "8.5–10", "> 10"]


def save(fig, path):
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)


def _rows():
    """y position of each alternative, with a gap between the strategy groups."""
    y, rows = 0.0, {}
    for ids in GROUPS.values():
        for sid in ids:
            rows[sid] = y
            y += 1
        y += .5
    return rows


def _marker(sid):
    _, colour, dash = STRATEGIES[sid]
    return dict(color=colour, mfc="none" if dash == DASHED else colour, mew=.8)


def example_cycle(weekly, path):
    """One cycle week by week: temperature by depth, mean weight per group, treatment weeks."""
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


def gap_distribution(site, path):
    """Cumulative distribution of the site cost gap for submerged and semi-closed production."""
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
        for sid in SINGLE:
            x = np.sort(site[f"gap_{sid}"].dropna().to_numpy())
            y = np.arange(1, len(x) + 1) / len(x)
            ax.step(x, y, where="post", **line(sid))
            share = (x < 0).mean()
            ax.plot([0], [share], "o", ms=4, **_marker(sid))
            ax.annotate(f"{100 * share:.0f}% of sites", (0, share), xytext=(-8, 6 if sid == "submerged" else -12),
                        textcoords="offset points", ha="right", fontsize=7.5, color=STRATEGIES[sid][1])
        ax.axvline(0, color=MUTED, lw=.8, ls=":")
        ax.set_xlabel("Levelised cost minus conventional (NOK per kg round weight)")
        ax.set_ylabel("Share of sites")
        ax.set_ylim(0, 1)
        ax.legend(loc="lower right")
        fig.tight_layout()
        save(fig, path)


def _fit(ax, x, y, colour=INK, label=None, logx=False):
    """OLS line through the points; returns the slope."""
    xx = np.log(x) if logx else x
    slope, intercept = np.polyfit(xx, y, 1)
    grid = np.linspace(xx.min(), xx.max(), 50)
    ax.plot(np.exp(grid) if logx else grid, intercept + slope * grid, color=colour, lw=1.4, label=label)
    return slope


def temperature_growth(site, path):
    """Temperature against days to harvest and against conventional production cost (one point per site)."""
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.9), layout="constrained")
        panels = [("days_to_harvest_conventional", "Days to harvest, conventional", "{:+.0f} days per °C"),
                  ("lcop_conventional", "Production cost, conventional\n(NOK per kg round weight)", "{:+.2f} NOK/kg per °C")]
        for ax, (column, label, fmt) in zip(axes, panels):
            points = ax.scatter(site.temperature_c, site[column], c=site.lat, cmap="cividis", s=9, alpha=.8, linewidths=0)
            slope = _fit(ax, site.temperature_c, site[column])
            ax.text(.97, .95, fmt.format(slope), transform=ax.transAxes, ha="right", va="top", fontsize=8, color=INK)
            ax.set_xlabel("Mean temperature at 1–15 m (°C)")
            ax.set_ylabel(label)
        bar = fig.colorbar(points, ax=axes, shrink=.85, pad=.02)
        bar.set_label("Latitude (°N)", fontsize=7.5)
        bar.ax.tick_params(labelsize=7)
        save(fig, path)


def burden_and_exposure(site, path):
    """(a) Cost gap against treatment burden, medians in 2-week bins with the 10th-90th percentile band;
    (b) the submerged gap, adjusted for treatment burden, against R (lice at depth relative to the surface).

    R and burden are correlated across sites, so (b) shows the gap net of the linear burden effect
    (residual plus mean); the slope then matches the regression table.
    """
    edges = np.arange(0, 16.1, 2)
    bins = pd.cut(site.treatment_weeks_per_year.clip(upper=15.99), edges, include_lowest=True)  # keeps burden 0
    mid = (edges[:-1] + edges[1:]) / 2
    with plt.rc_context(STYLE):
        fig, (left, right) = plt.subplots(1, 2, figsize=(WIDTH, 2.9), gridspec_kw=dict(width_ratios=[1.3, 1]),
                                          layout="constrained")
        for sid in SINGLE:
            g = site[f"gap_{sid}"].groupby(bins, observed=False)
            med, lo, hi = g.median(), g.quantile(.1), g.quantile(.9)
            colour = STRATEGIES[sid][1]
            left.fill_between(mid, lo, hi, color=colour, alpha=.15, lw=0)
            left.plot(mid, med, marker="o", ms=3.5, **line(sid, lw=1.6))
        left.axhline(0, color=MUTED, lw=.8, ls=":")
        left.set_xlabel("Treatment weeks per year (conventional)")
        left.set_ylabel("Levelised cost minus conventional\n(NOK per kg round weight)")
        left.legend(loc="upper right", title="Median, 10th–90th percentile", title_fontsize=7)
        left.set_xticks(edges)
        left.set_xticklabels([f"{e:.0f}" if e < 16 else "16+" for e in edges])
        d = site.dropna(subset=["lice_exposure_ratio"])
        slope_b, intercept_b = np.polyfit(d.treatment_weeks_per_year, d.gap_submerged, 1)
        adjusted = d.gap_submerged - slope_b * (d.treatment_weeks_per_year - d.treatment_weeks_per_year.mean())
        right.plot(d.lice_exposure_ratio, adjusted, "o", ms=2.6, alpha=.55, **_marker("submerged"))
        slope = _fit(right, d.lice_exposure_ratio, adjusted, colour=INK, logx=True)
        right.text(.03, .95, f"{slope * np.log(2):+.2f} NOK/kg per doubling of R", transform=right.transAxes,
                   ha="left", va="top", fontsize=7.5, color=INK)
        right.axhline(0, color=MUTED, lw=.8, ls=":")
        right.set_xscale("log")
        right.set_xlabel("R: lice at 15–19 m relative to 1–15 m")
        right.set_ylabel("Submerged minus conventional,\nadjusted for treatment burden")
        save(fig, path)


def decision_map(site, path):
    """Which system is cheapest, by treatment burden and temperature: one tile per class of site."""
    b = pd.cut(site.treatment_weeks_per_year, BURDEN_BINS, labels=BURDEN_LABELS)
    t = pd.cut(site.temperature_c, TEMP_BINS, labels=TEMP_LABELS)
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH * .62, 3.0))
        for i, bl in enumerate(BURDEN_LABELS):
            for j, tl in enumerate(TEMP_LABELS):
                g = site[b.eq(bl) & t.eq(tl)]
                shares = g.cheapest.value_counts(normalize=True).reindex(SYSTEM_COLOUR, fill_value=0)
                winner = shares.idxmax()
                ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=SYSTEM_COLOUR[winner], alpha=.25 + .5 * shares.max(),
                                           edgecolor="white", lw=2))
                ax.text(j + .5, i + .62, SYSTEM_LABEL[winner], ha="center", va="center", fontsize=8.5, color=INK, fontweight="bold")
                ax.text(j + .5, i + .36, f"{100 * shares.max():.0f}% of {len(g)} sites", ha="center", va="center", fontsize=7, color=INK)
                ax.text(j + .5, i + .16, " / ".join(f"{100 * shares[s]:.0f}" for s in SYSTEM_COLOUR),
                        ha="center", va="center", fontsize=6.5, color=MUTED)
        ax.set_xlim(0, 3)
        ax.set_ylim(0, 3)
        ax.set_xticks(np.arange(3) + .5, TEMP_LABELS)
        ax.set_yticks(np.arange(3) + .5, BURDEN_LABELS)
        ax.set_xlabel("Mean temperature at 1–15 m (°C)")
        ax.set_ylabel("Treatment weeks per year")
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
        ax.set_title("Cheapest system (share of sites: Conv / Sub / SC)", loc="left", fontsize=8.5, color=INK)
        save(fig, path)


def maps(site, path):
    """Sites on the coast: treatment burden, the submerged and semi-closed cost gaps, the cheapest system."""
    d = site.dropna(subset=["lat", "lon"])
    limit = float(np.ceil(d[[f"gap_{s}" for s in SINGLE]].abs().quantile(.98).max()))
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 4, figsize=(WIDTH, 4.6), sharey=True, layout="constrained")
        kw = dict(s=7, edgecolors="none")
        bar = dict(location="bottom", shrink=.9, pad=.03, aspect=25)
        p0 = axes[0].scatter(d.lon, d.lat, c=d.treatment_weeks_per_year.clip(upper=15), cmap="YlOrBr", **kw)
        fig.colorbar(p0, ax=axes[0], **bar).set_label("Treatment weeks/yr", fontsize=7)
        norm = TwoSlopeNorm(vcenter=0, vmin=-limit, vmax=limit)
        for ax, sid in zip(axes[1:3], SINGLE):
            p = ax.scatter(d.lon, d.lat, c=d[f"gap_{sid}"], cmap="RdBu_r", norm=norm, **kw)
            fig.colorbar(p, ax=ax, **bar).set_label("Minus conventional (NOK/kg)", fontsize=7)
        systems = list(SYSTEM_COLOUR)
        codes = d.cheapest.map({s: i for i, s in enumerate(systems)})
        p3 = axes[3].scatter(d.lon, d.lat, c=codes, cmap=ListedColormap([SYSTEM_COLOUR[s] for s in systems]), vmin=-.5, vmax=2.5, **kw)
        key = fig.colorbar(p3, ax=axes[3], ticks=range(3), **bar)
        key.ax.set_xticklabels(["Conv", "Sub", "SC"], fontsize=7)
        key.set_label("Cheapest of the three", fontsize=7)
        for ax, title in zip(axes, ["Treatment burden", "Submerged", "Semi-closed", "Cheapest system"]):
            ax.set_aspect(1 / np.cos(np.deg2rad(65)))
            ax.set_title(title, fontsize=8.5)
            ax.tick_params(labelsize=6.5)
            ax.set_xlabel("°E", fontsize=7)
        axes[0].set_ylabel("°N")
        save(fig, path)


def breakeven(site, national, path):
    """National treatment burden (site-years) above the break-even burden per strategy across sites."""
    rows = _rows()
    with plt.rc_context(STYLE):
        fig, (top, bottom) = plt.subplots(2, 1, figsize=(WIDTH, 4.4), sharex=True,
                                          gridspec_kw=dict(height_ratios=[1, 1.1]))
        top.hist(national.clip(upper=30), bins=np.arange(0, 31, 1), color="#c9c7c0", edgecolor="white", lw=.5)
        top.set_ylabel("Site-years")
        top.set_title("Conventional site-years 2024–2025, treatment weeks per year", loc="left", fontsize=8.5, color=INK)
        for sid, y in rows.items():
            b = site[f"breakeven_{sid}"].dropna()
            lo, mid, hi = (b.quantile(q, interpolation="nearest") for q in (.1, .5, .9))
            colour = STRATEGIES[sid][1]
            bottom.plot([min(lo, 30), min(hi, 30)], [y, y], color=colour, lw=4, alpha=.35, solid_capstyle="butt")
            if np.isfinite(mid):
                bottom.plot([mid], [y], "o", ms=5, **_marker(sid))
            else:
                bottom.text(29.7, y, "median above 30", color=MUTED, ha="right", va="center", fontsize=7)
        bottom.set_yticks(list(rows.values()), [STRATEGIES[s][0] for s in rows])
        bottom.set_ylim(max(rows.values()) + .5, -.5)
        bottom.grid(axis="y", visible=False)
        bottom.set_title("Break-even burden across sites (median, 10th–90th percentile)", loc="left", fontsize=8.5, color=INK)
        bottom.set_xlim(0, 30)
        bottom.set_xlabel("Treatment weeks per year")
        fig.tight_layout()
        save(fig, path)


def breakeven_example(runs, key, path):
    """Cost per kg against synthetic treatment weeks per year for one cycle, one panel per group."""
    g = runs[runs.key.eq(key)].sort_values("burden")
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
        axes[0].set_ylabel("Production cost\n(NOK per kg round weight)")
        fig.tight_layout()
        save(fig, path)
