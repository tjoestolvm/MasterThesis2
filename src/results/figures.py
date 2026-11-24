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
from aquaculture_model import ModelConfig
from production_strategies.staged import lice_free_weeks
from .style import STYLE, STRATEGIES, GROUPS, ALTERNATIVES, WIDTH, INK, MUTED, DASHED, OPEN, SUBMERGED, CLOSED, REFERENCE, line
from .sites import SINGLE, cheapest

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


def _transfer(g):
    """Transfer date and the lice-free period of a staged run: (date, period start, period end) or None.

    The transfer is the week with moved fish; the fish are in the grow-out cages from that week's
    state date. The lice-free weeks are the model's own rule (production_strategies.staged)."""
    moved = g[g.moved_fish.gt(0)]
    if moved.empty or not g.stage.eq("nursery").any():  # the split of a one-system run also moves fish
        return None
    growout = g[g.stage.eq("growout")]
    free = lice_free_weeks(growout.rename(columns={"temperature_c": "temperature_celsius"}), ModelConfig())
    dates = pd.to_datetime(growout.date[free.to_numpy()])
    start = pd.Timestamp(moved.state_date.iloc[0])
    end = dates.max() + pd.Timedelta(days=7) if len(dates) else start
    return start, start, end


def example_cycle(weekly, path, title=None, observed_fallow=None):
    """One cycle week by week: temperature by depth, mean weight of every strategy, treatment weeks.

    Staged strategies show the transfer (triangle) and the lice-free period after it (shaded);
    a dotted vertical line marks the observed start of fallowing at the site."""
    with plt.rc_context(STYLE):
        fig, (top, mid, bottom) = plt.subplots(3, 1, figsize=(WIDTH, 6.6), sharex=True,
                                               gridspec_kw=dict(height_ratios=[1, 1.3, 1]))
        def series(sid):
            g = weekly[weekly.scenario_id.eq(sid)].sort_values("date")
            return pd.to_datetime(g.date), g
        for sid, name in (("conventional", "1–15 m"), ("submerged", "15–30 m"), ("semi_closed", "35 m intake")):
            d, g = series(sid)
            top.plot(d, g.temperature_c, **line(sid, label=name, lw=1.3, color=STRATEGIES[sid][1]))
        top.set_ylabel("Temperature (°C)")
        top.legend(loc="lower right", bbox_to_anchor=(1, 1), ncol=3, fontsize=7.5)  # above the panel, right of the title
        if title:
            top.set_title(title, loc="left", fontsize=8.5, color=INK, pad=16)  # above the legend row
        transfers = {}
        for sid in STRATEGIES:
            d, g = series(sid)
            mid.plot(d, g.weight_end_g / 1000, **line(sid, lw=1.3))
            if (t := _transfer(g)) is not None:
                transfers[sid] = t
                at = g.loc[pd.to_datetime(g.date).eq(t[0]), "weight_start_g"]
                mid.plot([t[0]], at / 1000, "^", ms=5, color=STRATEGIES[sid][1], mfc="white", mew=1, zorder=5)
        mid.axhline(5, color=MUTED, lw=.8, ls=":")
        mid.set_ylabel("Mean weight (kg)")
        mid.legend(loc="lower right", ncol=2, fontsize=7, frameon=True, facecolor="white", edgecolor="none", framealpha=.9)
        rows = list(STRATEGIES)
        for sid in rows:
            d, g = series(sid)
            y = len(rows) - 1 - rows.index(sid)
            if sid in transfers:
                date, start, end = transfers[sid]
                bottom.plot([start, end], [y, y], color=STRATEGIES[sid][1], lw=7, alpha=.18, solid_capstyle="butt")
                bottom.plot([date], [y], "^", ms=5, color=STRATEGIES[sid][1], mfc="white", mew=1, zorder=5)
            treated = d[g.treatment_count.gt(0).to_numpy()]
            bottom.plot(treated, [y] * len(treated), "|", color=STRATEGIES[sid][1], ms=8, mew=1.5)
        bottom.set_yticks(range(len(rows)), [STRATEGIES[s][0] for s in reversed(rows)])
        bottom.set_ylim(-.6, len(rows) - .4)
        bottom.grid(axis="y", visible=False)
        bottom.set_title("Weeks with treatment", loc="left", fontsize=8.5, color=INK)
        handles = []
        if observed_fallow is not None and pd.notna(observed_fallow):
            for ax in (top, mid, bottom):
                ax.axvline(pd.Timestamp(observed_fallow), color=INK, lw=.9, ls=(0, (1.5, 2.5)), zorder=0)
            handles.append(plt.Line2D([], [], color=INK, lw=.9, ls=(0, (1.5, 2.5)), label="Observed start of fallowing"))
        if transfers:
            handles += [plt.Line2D([], [], marker="^", ls="", ms=5, color=MUTED, mfc="white", mew=1, label="Transfer"),
                        plt.Line2D([], [], color=MUTED, lw=7, alpha=.25, label="Lice-free period after transfer")]
        if handles:
            bottom.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.28), ncol=3, fontsize=7)
        bottom.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
        bottom.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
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
                bottom.text(29.7, y, "median: none within the sweep", color=MUTED, ha="right", va="center", fontsize=7)
        bottom.set_yticks(list(rows.values()), [STRATEGIES[s][0] for s in rows])
        bottom.set_ylim(max(rows.values()) + .5, -.5)
        bottom.grid(axis="y", visible=False)
        bottom.set_title("Break-even burden across sites (median, 10th–90th percentile)", loc="left", fontsize=8.5, color=INK)
        bottom.set_xlim(0, 30)
        bottom.set_xlabel("Treatment weeks per year")
        fig.tight_layout()
        save(fig, path)


def breakeven_example(runs, key, path):
    """Cost per kg against treatment weeks per year for one cycle, one panel per group. The burden axis
    is the conventional cohort's realised treatment weeks per year with fish at each sweep level."""
    g = runs[runs.key.eq(key)].sort_values("burden")
    conv = g[g.scenario_id.eq("conventional")]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, len(GROUPS), figsize=(WIDTH, 2.6), sharey=True)
        for ax, (title, ids) in zip(axes, GROUPS.items()):
            ax.plot(conv.treatment_weeks_per_year, conv.lcop_nok_per_kg_round, **line("conventional"))
            for sid in ids:
                s = g[g.scenario_id.eq(sid)]
                ax.plot(s.treatment_weeks_per_year, s.lcop_nok_per_kg_round, **line(sid))
            ax.set_title(title, fontsize=8)
            ax.set_xlim(0, 30)
            ax.set_xlabel("Treatment weeks per year")
            ax.legend(loc="upper left", fontsize=6.5)
        axes[0].set_ylabel("Production cost\n(NOK per kg round weight)")
        fig.tight_layout()
        save(fig, path)


def tornado(frame, spec, path, strategies):
    """Median cost gap to conventional when one factor moves to its low or high value: one full-width
    panel per strategy, stacked.

    Factors that do not move a panel's gap are left out of it. Bars start at the base median; the light
    bar is the low value, the dark bar the high value, each labelled with the gap it gives.
    """
    labels = {f["id"]: f["label"] for f in spec["factors"]}
    frame = frame.assign(swing=(frame.high - frame.low).abs())
    order = frame.groupby("factor").swing.mean().sort_values().index  # same order in every panel, largest on top
    panels = {sid: frame[frame.scenario_id.eq(sid)].set_index("factor").loc[order].query("swing > 1e-6")
              for sid in strategies}
    shown = frame[frame.scenario_id.isin(strategies)]
    lo, hi = min(shown[["base", "low", "high"]].min().min(), 0), max(shown[["base", "low", "high"]].max().max(), 0)
    pad = .12 * (hi - lo)
    with plt.rc_context(STYLE):
        heights = [len(d) + 1.2 for d in panels.values()]
        fig, axes = plt.subplots(len(strategies), 1, figsize=(WIDTH, .27 * sum(heights) + .6), sharex=True,
                                 gridspec_kw=dict(height_ratios=heights))
        for ax, (sid, d) in zip(np.atleast_1d(axes), panels.items()):
            colour = STRATEGIES[sid][1]
            y = np.arange(len(d))
            base = d.base.iloc[0] if len(d) else 0.0
            ax.barh(y, d.low - base, left=base, color=colour, alpha=.3, height=.7, label="Low value")
            ax.barh(y, d.high - base, left=base, color=colour, alpha=.85, height=.7, label="High value")
            for yi, (a, b) in enumerate(zip(d.low, d.high)):
                for v in {a, b}:
                    if abs(v - base) > .02:
                        ax.text(v + (.03 if v > base else -.03) * (hi - lo), yi, f"{v:+.2f}", va="center",
                                ha="left" if v > base else "right", fontsize=6.5, color=MUTED)
            ax.axvline(base, color=INK, lw=.8)
            ax.axvline(0, color=MUTED, lw=.8, ls=DASHED, label="Equal cost")
            ax.set_yticks(y, [labels[f] for f in d.index], fontsize=7.5)
            ax.set_ylim(-.6, len(d) - .4)
            ax.grid(axis="y", visible=False)
            ax.set_title(f"{STRATEGIES[sid][0]} (base {base:+.2f} NOK/kg)", loc="left", fontsize=8.5, color=INK)
        first = np.atleast_1d(axes)[0]
        first.set_xlim(lo - pad, hi + pad)
        first.legend(loc="lower right", fontsize=7)
        np.atleast_1d(axes)[-1].set_xlabel("Cost gap to conventional (NOK/kg, median across sites)")
        fig.tight_layout()
        save(fig, path)


def investment_burden_map(frame, national, path):
    """Share of sites where a semi-closed strategy is cheaper than conventional, by treatment burden
    (synthetic schedules) and semi-closed investment (multiple of the base unit price)."""
    from .sensitivity import SC_STRATEGIES
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("closed", ["#ffffff", CLOSED])
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(3, 2, figsize=(WIDTH, 7.4), sharex=True, sharey=True)
        for ax, sid in zip(axes.flat, SC_STRATEGIES):
            d = frame[frame.scenario_id.eq(sid)].pivot(index="multiplier", columns="burden", values="share_cheaper")
            mesh = ax.pcolormesh(d.columns, d.index, 100 * d.to_numpy(), cmap=cmap, vmin=0, vmax=100, shading="nearest")
            cs = ax.contour(d.columns, d.index, 100 * d.to_numpy(), levels=[50], colors=INK, linewidths=1)
            ax.clabel(cs, fmt="50%%", fontsize=6.5)
            ax.axhline(1, color=MUTED, lw=.8, ls=DASHED)
            ax.axvline(national.median(), color=MUTED, lw=.8, ls=":")
            ax.set_title(STRATEGIES[sid][0], loc="left", fontsize=8.5, color=INK)
            ax.grid(False)
        axes.flat[-1].axis("off")
        for ax in axes[:, 0]:
            ax.set_ylabel("Semi-closed investment (× base)")
        for ax in axes[-1, :1].tolist() + [axes[-2, 1]]:
            ax.set_xlabel("Treatment weeks per year")
        axes[-2, 1].tick_params(labelbottom=True)
        cbar = fig.colorbar(mesh, ax=axes.flat[-1], orientation="horizontal", fraction=.5, pad=0)
        cbar.set_label("Sites where cheaper than conventional (%)")
        axes.flat[-1].text(.0, .95, "Dashed: base investment (60 MNOK).\nDotted: national median burden 2024–25.",
                           transform=axes.flat[-1].transAxes, va="top", fontsize=7, color=MUTED)
        fig.tight_layout()
        save(fig, path)


def site_ranking(ranking, path, n=20, price=80):
    """The n most and n least profitable sites: result per kg at `price` with the site's cheapest strategy
    (bar, coloured by strategy) and with conventional production (tick)."""
    colours = {"conventional": SYSTEM_COLOUR["conventional"], "submerged": SUBMERGED, "semi_closed": CLOSED}
    hatch = {s: "////" for s in ALTERNATIVES if s not in colours}
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 5.6), sharex=True)
        parts = [("Top", ranking.head(n)), ("Bottom", ranking.tail(n))]
        for ax, (title, d) in zip(axes, parts):
            y = np.arange(len(d))
            for yi, r in zip(y, d.itertuples()):
                staged = r.best_strategy in hatch
                colour = STRATEGIES[r.best_strategy][1] if staged else colours[r.best_strategy]
                ax.barh(yi, r.result_best, color="white" if staged else colour, edgecolor=colour,
                        hatch=hatch.get(r.best_strategy), height=.72, lw=.8)
                ax.plot([r.result_conventional] * 2, [yi - .36, yi + .36], color=INK, lw=1.2)
            ax.set_yticks(y, [f"{r.rank}. {r.locality_name} (PO{r.production_area})" for r in d.itertuples()],
                          fontsize=6.5)
            ax.set_ylim(len(d) - .5, -.5)
            ax.axvline(0, color=MUTED, lw=.8)
            ax.grid(axis="y", visible=False)
            ax.set_title(f"{title} {n} of {len(ranking)} sites", loc="left", fontsize=8.5, color=INK)
        handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colours.values()]
        labels = ["Conventional", "Submerged", "Semi-closed"]
        used = [s for s in ranking.best_strategy.unique() if s in hatch]
        handles += [plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=STRATEGIES[s][1], hatch="////") for s in used]
        labels += [STRATEGIES[s][0] for s in used]
        handles.append(plt.Line2D([], [], color=INK, lw=1.2))
        labels.append("Conventional production at the site")
        fig.supxlabel(f"Result at {price} NOK/kg (NOK per kg round weight)", fontsize=8.5, y=.08)
        fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=7, frameon=False, bbox_to_anchor=(.5, -.01))
        fig.tight_layout(rect=(0, .09, 1, 1))
        save(fig, path)


def switching_gain(gain, path, n=50):
    """The n sites that gain most per kg by replacing conventional production with their best
    alternative (bar coloured by that alternative, labelled with the gain)."""
    colours = {"submerged": SUBMERGED, "semi_closed": CLOSED}
    d = gain.head(n)
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, .155 * n + 1.3))
        y = np.arange(len(d))
        for yi, r in zip(y, d.itertuples()):
            staged = r.best_alternative not in colours
            colour = STRATEGIES[r.best_alternative][1] if staged else colours[r.best_alternative]
            ax.barh(yi, r.gain_nok_per_kg, color="white" if staged else colour, edgecolor=colour,
                    hatch="////" if staged else None, height=.72, lw=.8)
            ax.text(r.gain_nok_per_kg + .06, yi, f"{r.gain_nok_per_kg:+.2f}", va="center", ha="left", fontsize=6,
                    color=MUTED)
        ax.set_yticks(y, [f"{r.rank}. {r.locality_name} (PO{r.production_area})" for r in d.itertuples()], fontsize=6.5)
        ax.set_ylim(len(d) - .5, -.5)
        ax.set_xlim(0, d.gain_nok_per_kg.max() * 1.12)
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_ticks_position("both")
        ax.tick_params(axis="x", labeltop=True)
        ax.set_title(f"The {n} of {len(gain)} sites that gain most from leaving conventional production",
                     loc="left", fontsize=8.5, color=INK, pad=18)
        ax.set_xlabel("Cost saving of the best alternative (NOK/kg round weight)")
        used = [s for s in ALTERNATIVES if s in set(d.best_alternative)]
        handles = [plt.Rectangle((0, 0), 1, 1, color=colours[s]) if s in colours else
                   plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=STRATEGIES[s][1], hatch="////") for s in used]
        ax.legend(handles, [STRATEGIES[s][0] for s in used], loc="lower right", fontsize=7)
        fig.tight_layout()
        save(fig, path)


SWITCH, STAY = "#2e9e4f", "#d0453a"
REGION_AREAS = {"South (PO1–2)": [1, 2], "West (PO3–4)": [3, 4], "Møre and Mid-Norway (PO5–7)": [5, 6, 7],
                "Helgeland to Lofoten (PO8–9)": [8, 9], "North (PO10–13)": [10, 11, 12, 13]}


def switch_or_stay(site, gain, path):
    """Where a site gains from leaving conventional production (any of the six alternatives is cheaper:
    green) and where it does not (red): on the coast and as shares by region."""
    d = site[["lat", "lon", "production_area"]].join(gain.gain_nok_per_kg).assign(switch=lambda x: x.gain_nok_per_kg > 0)
    with plt.rc_context(STYLE):
        fig, (ax, bars) = plt.subplots(1, 2, figsize=(WIDTH, 6.6), gridspec_kw=dict(width_ratios=[1.35, 1]))
        m = d.dropna(subset=["lat", "lon"])
        for flag, colour in ((False, STAY), (True, SWITCH)):
            g = m[m.switch.eq(flag)]
            ax.scatter(g.lon, g.lat, s=5, color=colour, edgecolors="none", alpha=.8)
        ax.set_aspect(1 / np.cos(np.deg2rad(65)))
        ax.set_xlabel("°E")
        ax.set_ylabel("°N")
        ax.set_title("Sites", loc="left", fontsize=8.5, color=INK)
        rows = [(name, d[d.production_area.isin(areas)]) for name, areas in REGION_AREAS.items()] + [("All sites", d)]
        y = np.arange(len(rows))[::-1].astype(float)
        y[-1] -= .4  # gap before the total
        for yi, (name, g) in zip(y, rows):
            share = g.switch.mean()
            bars.barh(yi, share, color=SWITCH, height=.65)
            bars.barh(yi, 1 - share, left=share, color=STAY, height=.65)
            bars.text(.02, yi, f"{100 * share:.0f}% ({g.switch.sum()})", va="center", ha="left", fontsize=7, color="white")
            bars.text(.98, yi, f"{100 * (1 - share):.0f}% ({(~g.switch).sum()})", va="center", ha="right", fontsize=7,
                      color="white")
        labels = [name.replace(" (", "\n(") + f"\n{len(g)} sites" for name, g in rows]
        bars.set_yticks(y, labels, fontsize=7)
        bars.set_xlim(0, 1)
        bars.set_xticks([0, .25, .5, .75, 1], ["0", "25", "50", "75", "100"])
        bars.set_xlabel("Share of sites (%)")
        bars.grid(axis="y", visible=False)
        bars.set_title("Share of sites by region", loc="left", fontsize=8.5, color=INK)
        handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (SWITCH, STAY)]
        fig.legend(handles, ["Gains from switching technology (an alternative is cheaper)",
                             "Stays with conventional (conventional is cheapest)"],
                   loc="lower center", ncol=1, fontsize=7, frameon=False, bbox_to_anchor=(.5, -.01))
        fig.tight_layout(rect=(0, .08, 1, 1))
        save(fig, path)


REGION_COLOUR = {"South (PO1–2)": "#e08a00", "West (PO3–4)": "#2a78d6", "Møre and Mid-Norway (PO5–7)": "#1baf7a",
                 "Helgeland to Lofoten (PO8–9)": "#8a5cc2", "North (PO10–13)": "#52514e"}


def area_gaps(site, variance, path, strategies=("submerged", "semi_closed")):
    """Cost gap to conventional by production area (box: quartiles, whiskers: 10th-90th percentile, dots: sites
    outside), with the share of the variance that lies between the areas. Two panels per row; panels in a
    figure share both axes."""
    areas = sorted(site.production_area.unique())
    share = variance.set_index("scenario_id").between_share
    rows = int(np.ceil(len(strategies) / 2))
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(rows, 2, figsize=(WIDTH, 4.9 if rows == 1 else 4.0 * rows), sharey=True, sharex=True, squeeze=False)
        for ax, sid in zip(axes.flat, strategies):
            data = [site.loc[site.production_area.eq(a), f"gap_{sid}"].dropna().to_numpy() for a in areas]
            colour = STRATEGIES[sid][1]
            ax.boxplot(data, vert=False, positions=range(len(areas)), whis=(10, 90), widths=.6, patch_artist=True,
                       boxprops=dict(facecolor=colour, alpha=.35, edgecolor=colour), medianprops=dict(color=INK, lw=1.2),
                       whiskerprops=dict(color=colour), capprops=dict(color=colour),
                       flierprops=dict(marker="o", ms=2, mfc=colour, mec="none", alpha=.5))
            ax.axvline(0, color=MUTED, lw=.8, ls=DASHED)
            ax.set_title(f"{STRATEGIES[sid][0]}" + "\n" + f"{100 * share[sid]:.0f}% of the variance between areas",
                         loc="left", fontsize=8.5, color=INK)
            ax.grid(axis="y", visible=False)
        for ax in axes[-1]:
            ax.set_xlabel("Cost gap to conventional (NOK/kg)")
        counts = site.production_area.value_counts()
        axes[0, 0].set_yticks(range(len(areas)), [f"PO{a} ({counts[a]})" for a in areas])
        axes[0, 0].set_ylim(len(areas) - .5, -.5)
        fig.tight_layout()
        save(fig, path)


def temperature_by_depth(frame, path):
    """Mean temperature over the year by depth band, one panel per region (weeks with fish of the compared cycles)."""
    from .context import DEPTH_BANDS
    colours = {"conventional": OPEN, "submerged": SUBMERGED, "semi_closed": CLOSED}
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(3, 2, figsize=(WIDTH, 6.6), sharex=True, sharey=True)
        for ax, region in zip(axes.flat, REGION_COLOUR):
            d = frame[frame.region.eq(region)]
            for sid, label in DEPTH_BANDS.items():
                g = d[d.scenario_id.eq(sid)].sort_values("week")
                ax.plot(g.week, g.temperature_c, color=colours[sid], lw=1.6, label=label)
            ax.set_title(region, loc="left", fontsize=8.5, color=INK)
        last = axes.flat[-1]
        last.axis("off")
        handles, labels = axes.flat[0].get_legend_handles_labels()
        last.legend(handles, labels, loc="center", fontsize=8, title="Depth band")
        for ax in axes[:, 0]:
            ax.set_ylabel("°C")
        for ax in [axes[-1, 0], axes[-2, 1]]:
            ax.set_xlabel("Week of the year")
            ax.tick_params(labelbottom=True)
        fig.tight_layout()
        save(fig, path)


def treatment_season(frame, path, smooth=3):
    """Share of active site-weeks with a reported treatment over the year, by region (centred moving average)."""
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 3.4))
        for region, colour in REGION_COLOUR.items():
            g = frame[frame.region.eq(region)].sort_values("week")
            y = g.share_treated.rolling(smooth, center=True, min_periods=1).mean()
            ax.plot(g.week, 100 * y, color=colour, lw=1.8, label=region)
        ax.set_xlabel("Week of the year")
        ax.set_ylabel("Site-weeks with a treatment (%)")
        ax.set_xlim(1, 52)
        ax.set_ylim(bottom=0)
        ax.legend(loc="upper left", fontsize=7, ncol=2)
        fig.tight_layout()
        save(fig, path)


def cycle_validation(frame, path, plausible_weeks=10):
    """Modelled weeks to harvest (conventional) against observed weeks from stocking to fallowing, per cycle."""
    used, other = frame[frame.used], frame[~frame.used]
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH * .72, WIDTH * .72))
        ax.scatter(other.observed_weeks, other.modelled_weeks, s=10, facecolors="none", edgecolors=REFERENCE, lw=.6,
                   label=f"Not used ({len(other)})")
        for region, colour in REGION_COLOUR.items():
            g = used[used.region.eq(region)]
            ax.scatter(g.observed_weeks, g.modelled_weeks, s=9, color=colour, alpha=.6, edgecolors="none",
                       label=f"{region} ({len(g)})")
        lo = float(np.floor(min(frame.observed_weeks.min(), frame.modelled_weeks.min()) / 10) * 10)
        hi = float(np.ceil(max(frame.observed_weeks.max(), frame.modelled_weeks.max()) / 10) * 10)
        ax.plot([lo, hi], [lo, hi], color=INK, lw=1, label="Modelled = observed")
        ax.plot([lo, hi], [lo + plausible_weeks, hi + plausible_weeks], color=MUTED, lw=.9, ls=DASHED,
                label=f"Plausibility limit (+{plausible_weeks} weeks)")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal")
        diff = used.modelled_weeks - used.observed_weeks
        r = np.corrcoef(used.observed_weeks, used.modelled_weeks)[0, 1]
        ax.text(.98, .03, f"Used cycles: median difference {diff.median():+.1f} weeks\n"
                f"within ±{plausible_weeks} weeks: {100 * diff.abs().le(plausible_weeks).mean():.0f}%, r = {r:.2f}",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color=MUTED)
        ax.set_xlabel("Observed weeks from stocking to fallowing")
        ax.set_ylabel("Modelled weeks to harvest (conventional)")
        ax.legend(loc="upper left", fontsize=6.5)
        fig.tight_layout()
        save(fig, path)


STABLE, CHANGES = "#4a4945", "#d6d4ce"
FLOW_ORDER = ["conventional", "submerged", "semi_closed"]


def _transitions(ax, pairs, block=.07, gap=.05):
    """Flow diagram: the cheapest system in a cycle (left) to the cheapest in the site's next cycle (right),
    band width = pairs of consecutive cycles, coloured by the earlier system; labels = share of the earlier."""
    n = len(pairs)
    flows = pd.crosstab(pairs.winner, pairs.next_winner).reindex(index=FLOW_ORDER, columns=FLOW_ORDER, fill_value=0) / n
    def stacks(totals):
        top, out = 1 + gap * (len(totals) - 1), {}
        for sid, h in totals.items():
            out[sid] = (top, top - h)
            top -= h + gap
        return out
    left, right = stacks(flows.sum(axis=1)), stacks(flows.sum(axis=0))
    lcur = {s: left[s][0] for s in FLOW_ORDER}
    rcur = {s: right[s][0] for s in FLOW_ORDER}
    x = np.linspace(block, 1 - block, 80)
    t = (x - block) / (1 - 2 * block)
    ease = t * t * (3 - 2 * t)
    for a in FLOW_ORDER:          # earlier cycle
        for b in FLOW_ORDER:      # next cycle
            h = flows.loc[a, b]
            if h <= 0:
                continue
            l0, r0 = lcur[a], rcur[b]
            lcur[a] -= h
            rcur[b] -= h
            upper = l0 + (r0 - l0) * ease
            ax.fill_between(x, upper, upper - h, color=SYSTEM_COLOUR[a], alpha=.75 if a == b else .35, lw=0)
            share = h / flows.loc[a].sum()
            if h > .025:
                ax.text(block + .02, l0 - h / 2, f"{100 * share:.0f}%", va="center", ha="left", fontsize=7, color=INK)
    for side, stack, x0, ha, xt in (("left", left, 0, "right", -.02), ("right", right, 1 - block, "left", 1.02)):
        totals = flows.sum(axis=1 if side == "left" else 0)
        for sid, (top, bottom) in stack.items():
            ax.add_patch(plt.Rectangle((x0, bottom), block, top - bottom, color=SYSTEM_COLOUR[sid], lw=0))
            ax.text(xt, (top + bottom) / 2, f"{SYSTEM_LABEL[sid]}\n{round(totals[sid] * n)} ({100 * totals[sid]:.0f}%)",
                    va="center", ha=ha, fontsize=7, color=INK)
    top = 1 + gap * 2
    ax.text(block / 2, top + .03, "Cheapest in\na cycle", ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.text(1 - block / 2, top + .03, "Cheapest in the\nnext cycle", ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.set_xlim(-.32, 1.32)
    ax.set_ylim(-.02, top + .16)
    ax.axis("off")


def winner_stability(site, pairs, path):
    """(a) Which system is cheapest in the next cycle at the same site, given the cheapest in a cycle
    (conventional, submerged or semi-closed; pairs of consecutive cycles). (b) Share of sites with two or more
    cycles whose cheapest system is the same in every cycle, by region."""
    multi = site[site.cycles > 1].assign(stable=lambda x: ~x.cheapest_changes.astype(bool))
    with plt.rc_context(STYLE):
        fig, (flow, bars) = plt.subplots(1, 2, figsize=(WIDTH, 4.0), gridspec_kw=dict(width_ratios=[1.15, 1]))
        _transitions(flow, pairs)
        flow.set_title(f"(a) From one cycle to the next\n{len(pairs)} pairs of consecutive cycles at {pairs.locality_id.nunique()} sites",
                       loc="left", fontsize=8.5, color=INK)
        rows = [(name, multi[multi.production_area.isin(a)]) for name, a in REGION_AREAS.items()] + [("All sites", multi)]
        y = np.arange(len(rows))[::-1].astype(float)
        y[-1] -= .4
        for yi, (name, g) in zip(y, rows):
            share = g.stable.mean()
            bars.barh(yi, share, color=STABLE, height=.65)
            bars.barh(yi, 1 - share, left=share, color=CHANGES, height=.65)
            bars.text(.02, yi, f"{100 * share:.0f}%", va="center", ha="left", fontsize=7, color="white")
            bars.text(.98, yi, f"{100 * (1 - share):.0f}%", va="center", ha="right", fontsize=7, color=INK)
        bars.set_yticks(y, [name.replace(" (", "\n(") + f"\n{len(g)} sites" for name, g in rows], fontsize=7)
        bars.set_xlim(0, 1)
        bars.set_xticks([0, .25, .5, .75, 1], ["0", "25", "50", "75", "100"])
        bars.set_xlabel("Share of sites with two or more cycles (%)", fontsize=8)
        bars.grid(axis="y", visible=False)
        bars.set_title("(b) Same cheapest system in every cycle?\nby region", loc="left", fontsize=8.5, color=INK)
        handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (STABLE, CHANGES)]
        bars.legend(handles, ["Same in every cycle", "Changes"], loc="upper center", bbox_to_anchor=(.5, -.13),
                    ncol=2, fontsize=7, frameon=False)
        fig.text(.01, .01, "Bands in (a): darker = the same system is cheapest again; % = share of the cycles where "
                 "the left-hand system was cheapest.", fontsize=6.5, color=MUTED)
        fig.tight_layout(rect=(0, .04, 1, 1))
        save(fig, path)


VALIDATION_PAIRS = {"cycle_validation_sub_sc": ("submerged", "semi_closed"),
                    "cycle_validation_post_smolt_open": ("sc_1kg_open", "sc_2kg_open"),
                    "cycle_validation_post_smolt_sub": ("sc_1kg_submerged", "sc_2kg_submerged")}


def cycle_validation_pair(frame, strategies, path, plausible_weeks=10):
    """As cycle_validation for two strategies side by side: modelled weeks from stocking to harvest against
    observed weeks from stocking to fallowing. The plausibility limit is applied to conventional production
    only (the system observed); it is drawn for reference."""
    lo = float(np.floor(min(frame.observed_weeks.min(), frame.modelled_weeks.min()) / 10) * 10)
    hi = float(np.ceil(max(frame.observed_weeks.max(), frame.modelled_weeks.max()) / 10) * 10)
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(WIDTH, WIDTH * .62), sharex=True, sharey=True)
        for ax, sid in zip(axes, strategies):
            f = frame[frame.scenario_id.eq(sid)]
            used, other = f[f.used], f[~f.used]
            ax.scatter(other.observed_weeks, other.modelled_weeks, s=8, facecolors="none", edgecolors=REFERENCE, lw=.5)
            for region, colour in REGION_COLOUR.items():
                g = used[used.region.eq(region)]
                ax.scatter(g.observed_weeks, g.modelled_weeks, s=7, color=colour, alpha=.6, edgecolors="none")
            ax.plot([lo, hi], [lo, hi], color=INK, lw=1)
            ax.plot([lo, hi], [lo + plausible_weeks, hi + plausible_weeks], color=MUTED, lw=.9, ls=DASHED)
            diff = used.modelled_weeks - used.observed_weeks
            r = np.corrcoef(used.observed_weeks, used.modelled_weeks)[0, 1]
            ax.text(.98, .03, f"Used cycles: median difference {diff.median():+.1f} weeks\n"
                    f"within ±{plausible_weeks} weeks: {100 * diff.abs().le(plausible_weeks).mean():.0f}%, r = {r:.2f}",
                    transform=ax.transAxes, ha="right", va="bottom", fontsize=6.5, color=MUTED,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=.8, pad=1.5))
            ax.set_title(STRATEGIES[sid][0], loc="left", fontsize=8.5, color=INK)
            ax.set_xlim(lo, hi)
            ax.set_ylim(lo, hi)
            ax.set_aspect("equal")
            ax.set_xlabel("Observed weeks from stocking to fallowing")
        axes[0].set_ylabel("Modelled weeks from stocking to harvest")
        handles = [plt.Line2D([], [], ls="", marker="o", ms=4, color=c, alpha=.8) for c in REGION_COLOUR.values()]
        handles += [plt.Line2D([], [], ls="", marker="o", ms=4, mfc="none", mec=REFERENCE),
                    plt.Line2D([], [], color=INK, lw=1), plt.Line2D([], [], color=MUTED, lw=.9, ls=DASHED)]
        labels = [*REGION_COLOUR, "Not used", "Modelled = observed",
                  f"+{plausible_weeks} weeks (plausibility limit, applied to conventional only)"]
        fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=6.5, frameon=False, bbox_to_anchor=(.5, 0))
        fig.tight_layout(rect=(0, .13, 1, 1))
        save(fig, path)


CHEAPEST_GROUPS = {"conventional": ("Conventional", "#52514e"), "submerged": ("Submerged", SUBMERGED),
                   "semi_closed": ("Semi-closed", CLOSED), "post_smolt_open": ("SC 1 or 2 kg → Open", "#e08a00"),
                   "post_smolt_sub": ("SC 1 or 2 kg → Sub", "#8a5cc2")}


def cycle_validation_cheapest(frame, cycles, path, plausible_weeks=10, price=80):
    """As cycle_validation (conventional), coloured by the most profitable of the seven strategies in the cycle:
    (a) lowest cost per kg (= highest result per kg at any price), (b) highest equivalent annual value at `price`
    (per year of site use). Staged strategies are grouped by grow-out system."""
    staged = {"sc_1kg_open": "post_smolt_open", "sc_2kg_open": "post_smolt_open",
              "sc_1kg_submerged": "post_smolt_sub", "sc_2kg_submerged": "post_smolt_sub"}
    eav = cycles[[f"eav{price}_{s}" for s in ["conventional", *ALTERNATIVES]]].idxmax(axis=1).str[len(f"eav{price}_"):]
    used, other = frame[frame.used].set_index("key"), frame[~frame.used]
    winners = {"(a) Lowest cost per kg": cheapest(cycles, ALTERNATIVES).replace(staged),
               f"(b) Highest value per year of site use (EAV, {price} NOK/kg)": eav.replace(staged)}
    lo = float(np.floor(min(frame.observed_weeks.min(), frame.modelled_weeks.min()) / 10) * 10)
    hi = float(np.ceil(max(frame.observed_weeks.max(), frame.modelled_weeks.max()) / 10) * 10)
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(WIDTH, WIDTH * .62), sharex=True, sharey=True)
        for ax, (title, winner) in zip(axes, winners.items()):
            ax.scatter(other.observed_weeks, other.modelled_weeks, s=8, facecolors="none", edgecolors=REFERENCE, lw=.5)
            w = winner.reindex(used.index)
            for sid, (label, colour) in CHEAPEST_GROUPS.items():
                g = used[w.eq(sid)]
                if len(g):
                    ax.scatter(g.observed_weeks, g.modelled_weeks, s=7, color=colour, alpha=.65, edgecolors="none")
            ax.plot([lo, hi], [lo, hi], color=INK, lw=1)
            ax.plot([lo, hi], [lo + plausible_weeks, hi + plausible_weeks], color=MUTED, lw=.9, ls=DASHED)
            ax.set_title(title, loc="left", fontsize=8, color=INK)
            ax.set_xlim(lo, hi)
            ax.set_ylim(lo, hi)
            ax.set_aspect("equal")
            ax.set_xlabel("Observed weeks from stocking to fallowing")
        axes[0].set_ylabel("Modelled weeks to harvest (conventional)")
        handles = [plt.Line2D([], [], ls="", marker="o", ms=4, color=c, alpha=.8) for _, c in CHEAPEST_GROUPS.values()]
        handles += [plt.Line2D([], [], ls="", marker="o", ms=4, mfc="none", mec=REFERENCE),
                    plt.Line2D([], [], color=INK, lw=1), plt.Line2D([], [], color=MUTED, lw=.9, ls=DASHED)]
        labels = [label for label, _ in CHEAPEST_GROUPS.values()] + [
            "Not used (no comparison)", "Modelled = observed", f"Plausibility limit (+{plausible_weeks} weeks)"]
        fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=6.5, frameon=False, bbox_to_anchor=(.5, 0))
        fig.tight_layout(rect=(0, .1, 1, 1))
        save(fig, path)


def treatment_season_by_area(frame, national, path, smooth=3):
    """Share of active site-weeks with a reported treatment over the year, one panel per production area
    (coloured by region), with all areas together in grey for reference (centred moving average)."""
    from .context import REGION_OF
    areas = sorted(frame.production_area.unique())
    ref = national.sort_values("week")
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(5, 3, figsize=(WIDTH, 8.4), sharex=True, sharey=True)
        for ax, po in zip(axes.flat, areas):
            g = frame[frame.production_area.eq(po)].sort_values("week")
            ax.plot(ref.week, 100 * ref.share_treated.rolling(smooth, center=True, min_periods=1).mean(),
                    color=REFERENCE, lw=1, label="All areas")
            ax.plot(g.week, 100 * g.share_treated.rolling(smooth, center=True, min_periods=1).mean(),
                    color=REGION_COLOUR[REGION_OF[int(po)]], lw=1.6, label="This area")
            n = int(g.sites.iloc[0])
            ax.set_title(f"PO{po} ({n} site{'s' if n != 1 else ''})", loc="left", fontsize=8, color=INK)
            ax.set_xlim(1, 52)
        top = 100 * frame.groupby("production_area").share_treated.apply(
            lambda x: x.rolling(smooth, center=True, min_periods=1).mean().max()).max()
        axes[0, 0].set_ylim(0, float(np.ceil(top / 5) * 5))
        for ax in axes.flat[len(areas):]:
            ax.axis("off")
        legend_ax = axes.flat[len(areas)]
        handles = [plt.Line2D([], [], color=REFERENCE, lw=1)] + [plt.Line2D([], [], color=c, lw=1.6)
                                                                  for c in REGION_COLOUR.values()]
        legend_ax.legend(handles, ["All areas"] + list(REGION_COLOUR), loc="center", fontsize=6.5, frameon=False)
        for ax in axes[:, 0]:
            ax.set_ylabel("Treated (%)")
        for ax in axes.flat[len(areas) - 3:len(areas)]:
            ax.set_xlabel("Week of the year")
            ax.tick_params(labelbottom=True)
        fig.tight_layout()
        save(fig, path)
