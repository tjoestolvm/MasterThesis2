"""Figures for the thesis and an overview page (no model is re-run here).

Reads outputs/partial_budget_model/<site>/cycle_<N>/results.json (run_partial_budget_model.py)
and writes
  outputs/partial_budget_model/figures/*.png and *.pdf   figures for the report (English)
  outputs/partial_budget_model/partial_budget_model.html  the figures and tables, for ourselves
"""
import html
import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from partial_budget_model import threshold

OUT_DIR = ROOT / "outputs/partial_budget_model"
FIG_DIR = OUT_DIR / "figures"
PAGE = OUT_DIR / "partial_budget_model.html"
SETTINGS = ROOT / "config/partial_budget_model.json"

STRATEGIES = {"submerged": ("Submerged", "#2a78d6"), "semi_closed": ("Semi-closed", "#1baf7a"),
              "semi_closed_to_open": ("Semi-closed → open", "#eb6834"),
              "semi_closed_to_submerged": ("Semi-closed → submerged", "#6250d6")}
SITE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
ITEMS = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "harvest": "Harvest and freight",
         "other_operating": "Other operating", "labour": "Labour", "infrastructure_capital": "Capital",
         "infrastructure_operation": "Maintenance and energy", "licence": "Licence (MTB)", "transfer": "Transfer"}
ASSUMPTIONS_EN = {"base": "Base assumptions", "beta_025": "Submerged: β = 0.25", "beta_1": "Submerged: β = 1",
                  "sc_keep_25": "Semi-closed keeps 25 % of treatments", "sc_mortality_open": "Semi-closed: open-net mortality"}
SCENARIOS_EN = {"worst": ("Worst case", "#c4461a"), "costs_high": ("High cost level", "#f0a07e"),
                "base": ("Base values", "#2b2b29"), "costs_low": ("Low cost level", "#8db7ea"),
                "best": ("Best case", "#1f62b8")}
VARIANTS_EN = {"rate_4": "Discount rate 4 %", "rate_10": "Discount rate 10 %",
               "treatment_50": "Treatment cost NOK 50,000", "treatment_150": "Treatment cost NOK 150,000",
               "feed_80": "Feed price −20 %", "feed_120": "Feed price +20 %",
               "maintenance_50": "Maintenance and energy −50 %", "maintenance_150": "Maintenance and energy +50 %",
               "labour_80": "Labour −20 %", "labour_120": "Labour +20 %", "smolts_80": "Smolt price −20 %",
               "smolts_120": "Smolt price +20 %", "harvest_80": "Harvest and freight −20 %",
               "harvest_120": "Harvest and freight +20 %", "other_80": "Other operating −20 %",
               "other_120": "Other operating +20 %", "no_licence": "No licence cost"}

plt.rcParams.update({"font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5, "legend.fontsize": 8,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e5e0", "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "figure.dpi": 100, "savefig.dpi": 220, "font.family": "DejaVu Sans"})
WIDTH = 6.3   # inches, the text width of the thesis


def panels(height, sharey=True):
    """2 x 2 panels, one per strategy; with sharey only the left column carries the row labels."""
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, height), sharey=sharey)
    return fig, axes


def legend_below(fig, handles, labels, ncol, rows=1):
    fig.legend(handles, labels, loc="lower center", ncol=ncol, frameon=False, bbox_to_anchor=(.5, 0))
    fig.tight_layout(rect=(0, .25 * rows / fig.get_figheight() + .02, 1, 1))


def save(fig, name):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png", bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)
    return f"figures/{name}.png"


def label(r):
    return f"{r['name']} {r['cycle']}"


def run_style(runs, r):
    sites = list(dict.fromkeys(x["site"] for x in runs))
    first = [x for x in runs if x["site"] == r["site"]][0] is r
    return SITE_COLORS[sites.index(r["site"]) % 4], "-" if first else "--", "o" if first else "s"


def groups(r):
    """Borrowed cycles (index > 0) by lice burden: good <= q25, typical q25-q75, bad >= q75."""
    b = np.array([s["burden"] for s in r["scenarios"]], float)
    idx = np.arange(1, len(b))
    q25, q75, q90 = np.quantile(b[idx], [.25, .75, .9])
    typ = idx[(b[idx] > q25) & (b[idx] < q75)]
    return dict(all=idx, good=idx[b[idx] <= q25], typ=typ if len(typ) else idx[(b[idx] >= q25) & (b[idx] <= q75)],
                bad=idx[b[idx] >= q75], vbad=idx[b[idx] >= q90]), b


def within(t):
    """A break-even burden that lies within the burdens of the borrowed cycles (or below
    them: cheaper in every lice situation seen). Above them the fitted line only reaches zero
    by extrapolation, so the alternative is never cheaper in the lice situations observed."""
    return bool(t) and t["burden"] is not None and t["burden"] <= t["x_max"]


def med(values, idx):
    v = [values[i] for i in idx if values[i] is not None]
    return float(np.median(v)) if v else np.nan


# ---------------------------------------------------------------------------- figures
def fig_burden(runs):
    """dLCOP against lice burden, one panel per strategy, one line per case cycle."""
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 6.2), sharex=True)
    xmax = max(max(s["burden"] for s in r["scenarios"][1:]) for r in runs)
    for ax, (sid, (name, _)) in zip(axes.flat, STRATEGIES.items()):
        for r in runs:
            if sid not in r["econ"]["base"]:
                continue
            color, ls, mk = run_style(runs, r)
            x = np.array([s["burden"] for s in r["scenarios"]][1:], float)
            y = np.array([np.nan if v is None else v for v in r["econ"]["base"][sid]["d"][1:]], float)
            ax.scatter(x, y, s=7, color=color, alpha=.35, marker=mk, linewidths=0)
            t = r["thresholds"]["economic"]["base"][sid]
            if t:
                xs = np.array([x.min(), x.max()])
                ax.plot(xs, t["intercept"] + t["slope"] * xs, color=color, ls=ls, lw=1.6, label=label(r))
                if t["burden"] is not None and x.min() <= t["burden"] <= x.max():
                    ax.plot(t["burden"], 0, marker="o", ms=5, mfc="white", mec=color, mew=1.5, zorder=5)
        ax.axhline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold")
        ax.set_xlim(0, xmax * 1.02)
    for ax in axes[1]:
        ax.set_xlabel("Treatment weeks per year")
    for ax in axes[:, 0]:
        ax.set_ylabel("ΔLCOP (NOK/kg gutted)")
    h, l = axes[0, 0].get_legend_handles_labels()
    legend_below(fig, h, l, ncol=4, rows=2)
    return save(fig, "fig_dlcop_vs_burden")


def fig_treatment_weeks(runs):
    """dLCOP against the treatment weeks open net pens carries out in the simulated cycle
    (not per year), one panel per strategy, one line per case cycle."""
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 6.2), sharex=True)
    base = runs[0]["baseline"]
    xs_all = [b["treatment_weeks"] for r in runs for b in r["bio"][base][1:] if b]
    for ax, (sid, (name, _)) in zip(axes.flat, STRATEGIES.items()):
        for r in runs:
            if sid not in r["econ"]["base"]:
                continue
            color, ls, mk = run_style(runs, r)
            pairs = [(b["treatment_weeks"], d) for b, d in zip(r["bio"][base][1:], r["econ"]["base"][sid]["d"][1:])
                     if b and d is not None]
            if not pairs:
                continue
            x, y = np.array(pairs, float).T
            ax.scatter(x, y, s=7, color=color, alpha=.35, marker=mk, linewidths=0)
            if len(set(x)) > 1:
                slope, intercept = np.polyfit(x, y, 1)
                xx = np.array([x.min(), x.max()])
                ax.plot(xx, intercept + slope * xx, color=color, ls=ls, lw=1.6, label=label(r))
        ax.axhline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold")
        ax.set_xlim(0, max(xs_all) * 1.02)
    for ax in axes[1]:
        ax.set_xlabel("Treatment weeks in the cycle, open net pens")
    for ax in axes[:, 0]:
        ax.set_ylabel("Cost − open net pens (NOK/kg gutted)")
    h, l = axes[0, 0].get_legend_handles_labels()
    legend_below(fig, h, l, ncol=4, rows=2)
    return save(fig, "fig_dlcop_vs_treatment_weeks")


def fig_thresholds(runs):
    """Break-even burden with its interval per case cycle, against the burden the case sees."""
    fig, axes = panels(1.6 + .55 * len(runs), sharey=True)
    ylab = [label(r) for r in runs]
    cap = 25    # axis limit; intervals beyond it are cut
    for ax, (sid, (name, color)) in zip(axes.flat, STRATEGIES.items()):
        for j, r in enumerate(runs):
            b = [s["burden"] for s in r["scenarios"]]
            q = np.quantile(b[1:], [.1, .9])
            ax.plot(q, [j, j], color="#d9d8d2", lw=6, solid_capstyle="round", zorder=1)
            ax.plot(b[0], j, marker="|", ms=9, mew=1.5, color="#2b2b29", zorder=3)
            t = r["thresholds"]["economic"]["base"].get(sid)
            if t and t["burden"] is not None and t["burden"] <= t["x_max"]:
                lo = max(0, t["lo"] if t["lo"] is not None else t["burden"])
                hi = min(cap, t["hi"] if t["hi"] is not None else t["burden"])
                ax.plot([min(lo, cap), hi], [j, j], color=color, lw=1.4, zorder=2)
                ax.plot(max(t["burden"], 0), j, "o", color=color, ms=5, zorder=4)
            else:
                # The fitted line does not reach zero within the burdens observed: the
                # alternative is not cheaper in any lice situation seen (no extrapolation).
                ax.text(cap, j, f"never ≤ {t['x_max']:.0f}" if t else "never", ha="right", va="center",
                        fontsize=7, color=color, fontweight="bold")
        ax.set_title(name, loc="left", fontweight="bold")
        ax.set_xlim(0, cap + .5)
    for ax in axes[1]:
        ax.set_xlabel("Treatment weeks per year")
    axes[0, 0].set_yticks(range(len(runs)), ylab)
    axes[0, 0].invert_yaxis()
    from matplotlib.lines import Line2D
    legend_below(fig, [Line2D([], [], color="#d9d8d2", lw=6), Line2D([], [], color="#2b2b29", marker="|", ls="", ms=9),
                       Line2D([], [], color="#5e5d58", marker="o", lw=1.4)],
                 ["Borrowed cycles, 10–90 %", "Case's own cycle", "Break-even burden, 90 % interval"], ncol=3)
    return save(fig, "fig_break_even_burden")


def fig_distribution(runs):
    """dLCOP over the borrowed cycles, per case cycle and strategy."""
    fig, axes = panels(1.4 + .55 * len(runs), sharey=True)
    rng = np.random.default_rng(1)
    for ax, (sid, (name, color)) in zip(axes.flat, STRATEGIES.items()):
        data = [[v for v in r["econ"]["base"][sid]["d"][1:] if v is not None] if sid in r["econ"]["base"] else [] for r in runs]
        ax.boxplot(data, positions=range(len(runs)), orientation="horizontal", widths=.55, showfliers=False,
                   medianprops=dict(color="#2b2b29"), boxprops=dict(color="#8a8984"), whiskerprops=dict(color="#8a8984"),
                   capprops=dict(color="#8a8984"))
        for j, d in enumerate(data):
            ax.scatter(d, j + rng.uniform(-.18, .18, len(d)), s=4, color=color, alpha=.45, linewidths=0, zorder=3)
            obs = runs[j]["econ"]["base"].get(sid, {}).get("d", [None])[0]
            if obs is not None:
                ax.plot(obs, j, marker="D", ms=4, mfc="white", mec="#2b2b29", zorder=4)
        ax.axvline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold")
    for ax in axes[1]:
        ax.set_xlabel("ΔLCOP vs open net pens (NOK/kg)")
    axes[0, 0].set_yticks(range(len(runs)), [label(r) for r in runs])
    axes[0, 0].invert_yaxis()
    from matplotlib.lines import Line2D
    legend_below(fig, [Line2D([], [], marker="D", ls="", mfc="white", mec="#2b2b29")], ["Case's own cycle"], ncol=1)
    return save(fig, "fig_dlcop_distribution")


def fig_items(r):
    """Partial budget per kg for the typical and the bad cycles of one case."""
    g, _ = groups(r)
    fig, axes = panels(5.4, sharey=True)
    keys = [k for k in ITEMS if any(abs(med([it[k] if it else None for it in r["items"][s]], g["all"]) or 0) > .05
                                    for s in r["items"])]
    y = np.arange(len(keys))
    for ax, (sid, (name, color)) in zip(axes.flat, STRATEGIES.items()):
        for off, (grp, shade) in zip((-.2, .2), (("typ", "#b9b8b2"), ("bad", "#2b2b29"))):
            vals = [np.mean([r["items"][sid][i][k] for i in g[grp] if r["items"][sid][i]]) for k in keys]
            ax.barh(y + off, vals, height=.38, color=color, alpha=.5 if grp == "typ" else 1)
        ax.axvline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold")
    for ax in axes[1]:
        ax.set_xlabel("NOK/kg vs open (− = cheaper)")
    axes[0, 0].set_yticks(y, [ITEMS[k] for k in keys])
    axes[0, 0].invert_yaxis()
    from matplotlib.patches import Patch
    legend_below(fig, [Patch(color="#8a8984", alpha=.5), Patch(color="#2b2b29")],
                 [f"Typical cycles (middle half), {label(r)}", "Bad cycles (top quarter)"], ncol=2)
    return save(fig, "fig_partial_budget")


def fig_conditions(runs, model):
    """Expected burden against temperature and salinity (Chapter 5), with the break-even burdens."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 3.4), sharey=True)
    for ax, name in zip(axes, ["temperature", "salinity"]):
        c = model["characteristics"][name]
        lo, hi = (6.0, 12.5) if name == "temperature" else (26.0, 34.5)
        xs = np.linspace(lo, hi, 100)
        ax.axvspan(c["p10"], c["p90"], color="#f0efea", zorder=0)
        ax.plot(xs, [threshold.expected_burden(x, model, name) for x in xs], color="#2b2b29", lw=1.8)
        for k, (sid, (sname, color)) in enumerate(STRATEGIES.items()):
            ts = [r["thresholds"]["economic"]["base"].get(sid) for r in runs]
            vals = [t["burden"] for t in ts if within(t)]
            if not vals:
                continue
            m = float(np.median(vals))
            ax.axhline(m, color=color, lw=1.4, ls="--",
                       label=f"{sname} ({len(vals)} of {len(runs)} cases)" if name == "temperature" else None)
            x = threshold.characteristic(m, model, name)
            if x is not None and lo <= x <= hi:
                ax.plot(x, m, "o", color=color, ms=5)
        ax.set_xlim(lo, hi)
        ax.set_xlabel("Temperature at 3 m (°C)" if name == "temperature" else "Salinity at 3 m")
    axes[0].set_ylabel("Expected treatment weeks per year")
    axes[0].set_ylim(0, 25)
    h, l = axes[0].get_legend_handles_labels()
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    legend_below(fig, h + [Line2D([], [], color="#2b2b29", lw=1.8), Patch(color="#f0efea")],
                 [f"Median break-even, {x}" for x in l] + ["Expected burden, other characteristics at median",
                                                            "Middle 80 % of sites"], ncol=2, rows=3)
    return save(fig, "fig_break_even_conditions")


def fig_assumptions(runs):
    """Break-even burden under the assumption variants of the alternatives."""
    names = [a for a in ASSUMPTIONS_EN if any(a in r["thresholds"]["assumptions"] for r in runs)]
    fig, axes = panels(1.6 + .5 * len(names), sharey=True)
    for ax, (sid, (name, color)) in zip(axes.flat, STRATEGIES.items()):
        for i, a in enumerate(names):
            for r in runs:
                t = r["thresholds"]["assumptions"].get(a, {}).get(sid)
                if t:
                    c, _, mk = run_style(runs, r)
                    if within(t):
                        ax.plot(t["burden"], i, marker=mk, color=c, ms=4.5, alpha=.85, ls="", label=label(r))
                    else:   # never cheaper within the burdens observed
                        ax.plot(26, i, marker=mk, mfc="none", mec=c, ms=4.5, ls="")
        ax.axvline(25, color="#d9d8d2", lw=.8)
        ax.set_title(name, loc="left", fontweight="bold")
        ax.set_xlim(0, 27)
        ax.set_xticks([0, 5, 10, 15, 20, 26], ["0", "5", "10", "15", "20", "never"])
    for ax in axes[1]:
        ax.set_xlabel("Treatment weeks per year")
    axes[0, 0].set_yticks(range(len(names)), [ASSUMPTIONS_EN[a] for a in names])
    axes[0, 0].invert_yaxis()
    seen = {}
    for ax in axes.flat:
        for h, l in zip(*ax.get_legend_handles_labels()):
            seen.setdefault(l, h)
    legend_below(fig, list(seen.values()), list(seen), ncol=4, rows=2)
    return save(fig, "fig_assumptions")


def fig_tornado(r):
    """Change in the median dLCOP when one input changes, for one case."""
    g, _ = groups(r)
    singles = [k for k, v in r["variants"].items() if v["kind"] in ("single", "perspective")]
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 6.0))
    for ax, (sid, (name, color)) in zip(axes.flat, STRATEGIES.items()):
        base = med(r["econ"]["base"][sid]["d"], g["all"])
        rows = [(VARIANTS_EN.get(k, k), med(r["econ"][k][sid]["d"], g["all"]) - base, r["variants"][k]["group"] or k) for k in singles]
        imp = {}
        for _, v, grp in rows:
            imp[grp] = max(imp.get(grp, 0), abs(v))
        rows.sort(key=lambda x: -imp[x[2]])
        rows = rows[:12]
        y = np.arange(len(rows))
        ax.barh(y, [v for _, v, _ in rows], color=["#eb6834" if v > 0 else "#2a78d6" for _, v, _ in rows], height=.65)
        ax.set_yticks(y, [n for n, _, _ in rows], fontsize=7)
        ax.invert_yaxis()
        ax.axvline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold", fontsize=8.5)
        ax.set_xlabel("Change in median ΔLCOP (NOK/kg)")
    from matplotlib.patches import Patch
    legend_below(fig, [Patch(color="#2a78d6"), Patch(color="#eb6834")],
                 [f"Alternative gains on open net pens ({label(r)})", "Alternative loses"], ncol=2)
    return save(fig, "fig_sensitivity")


def fig_scenarios(runs):
    """Median dLCOP in the five economic scenarios per case cycle."""
    fig, axes = panels(1.6 + .55 * len(runs), sharey=True)
    for ax, (sid, (name, _)) in zip(axes.flat, STRATEGIES.items()):
        for j, r in enumerate(runs):
            g, _ = groups(r)
            vals = {k: med(r["econ"][k][sid]["d"], g["all"]) for k in SCENARIOS_EN if k in r["econ"] and sid in r["econ"][k]}
            if "worst" in vals and "best" in vals:
                ax.plot([vals["best"], vals["worst"]], [j, j], color="#d9d8d2", lw=3, zorder=1)
            for k, v in vals.items():
                ax.plot(v, j, "o", color=SCENARIOS_EN[k][1], ms=4.5 if k != "base" else 5.5, zorder=3)
        ax.axvline(0, color="#5e5d58", lw=.9)
        ax.set_title(name, loc="left", fontweight="bold")
    for ax in axes[1]:
        ax.set_xlabel("Median ΔLCOP (NOK/kg)")
    axes[0, 0].set_yticks(range(len(runs)), [label(r) for r in runs])
    axes[0, 0].invert_yaxis()
    from matplotlib.lines import Line2D
    legend_below(fig, [Line2D([], [], marker="o", ls="", color=c) for _, c in SCENARIOS_EN.values()],
                 [n for n, _ in SCENARIOS_EN.values()], ncol=5)
    return save(fig, "fig_scenarios")


def fig_investment(runs):
    """Highest investment at which the alternative is as cheap per kg as open net pens."""
    panels = [("semi_closed", "be_semi", "Semi-closed unit", "semi_closed"),
              ("submerged", "be_sub", "Submergence equipment", "submerged")]
    cats = [("good", "Good cycles (lowest quarter)", "#a9c9ef"), ("typ", "Typical (middle half)", "#5a97e0"),
            ("bad", "Bad (top quarter)", "#2a6cc4"), ("vbad", "Very bad (top 10 %)", "#163a6e")]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.2 + .4 * len(runs)), sharey=True)
    for ax, (sid, key, title, inv) in zip(axes, panels):
        for j, r in enumerate(runs):
            g, _ = groups(r)
            vals = [med(r["econ"]["base"][sid][key], g[c]) for c, _, _ in cats]
            ax.plot([np.nanmin(vals), np.nanmax(vals)], [j, j], color="#d9d8d2", lw=3, zorder=1)
            for v, (_, _, color) in zip(vals, cats):
                ax.plot(v, j, "o", color=color, ms=5, zorder=3)
        ax.axvline(runs[0]["investment"][inv], color="#5e5d58", ls="--", lw=1.1)
        ax.set_title(title, loc="left", fontweight="bold")
    axes[0].set_xlabel("MNOK per unit")
    axes[1].set_xlabel("MNOK per cage")
    axes[0].set_yticks(range(len(runs)), [label(r) for r in runs])
    axes[0].invert_yaxis()
    from matplotlib.lines import Line2D
    legend_below(fig, [Line2D([], [], marker="o", ls="", color=c) for _, _, c in cats] +
                 [Line2D([], [], color="#5e5d58", ls="--")], [n for _, n, _ in cats] + ["Investment today"], ncol=3, rows=2)
    return save(fig, "fig_break_even_investment")


# ---------------------------------------------------------------------------- page
def threshold_table(runs, model):
    head = "".join(f"<th>{html.escape(n)}</th>" for n, _ in STRATEGIES.values())
    body = ""
    for r in runs:
        cells = ""
        for sid in STRATEGIES:
            t = r["thresholds"]["economic"]["base"].get(sid)
            if not t or t["burden"] is None or t["burden"] > t["x_max"]:
                cells += f"<td>aldri billigere<span class='sub'>i de lånte syklusene (opp til {t['x_max']:.0f})</span></td>" if t else "<td>–</td>"
                continue
            out = " (under alle lånte)" if t["burden"] < t["x_min"] else ""
            temp = t["temperature"]["value"]
            cells += (f"<td><b>{t['burden']:.1f}</b> ({t['lo']:.1f}–{t['hi']:.1f}){out}"
                      f"<span class='sub'>≈ {temp:.1f} °C</span></td>" if temp is not None else f"<td>{t['burden']:.1f}</td>")
        b = [s["burden"] for s in r["scenarios"]]
        body += (f"<tr><td>{html.escape(label(r))}<span class='sub'>PO {r['production_area']}, {len(b) - 1} lånte, "
                 f"egen syklus {b[0]:.1f} beh.uker/år</span></td>{cells}</tr>")
    return f"<table><thead><tr><th>Case-syklus</th>{head}</tr></thead><tbody>{body}</tbody></table>"


def main():
    s = json.loads(SETTINGS.read_text(encoding="utf-8"))
    runs = []
    for site_key, cycle in s["runs"]:
        f = OUT_DIR / site_key / f"cycle_{cycle}" / "results.json"
        if f.is_file():
            r = json.loads(f.read_text(encoding="utf-8"))
            if "econ" in r:
                runs.append(r)
    if not runs:
        raise SystemExit("No results; run run_partial_budget_model.py first")
    case = next((r for r in runs if [r["site"], r["cycle"]] == s["figure_case"]), runs[0])
    model = s["burden_model"]
    figs = [
        (fig_burden(runs), "Slik finner vi terskelen",
         "Hvert punkt er én ekte lusesyklus vi har lånt. Vannrett: hvor mange uker åpen merd måtte behandle per år i den syklusen. "
         "Loddrett: hvor mye dyrere (over null) eller billigere (under null) strategien ble per kg enn åpen merd. Linjen er tilpasset for hver case-syklus "
         "og faller fordi strategien tjener mer jo mer lus det er. Der linjen krysser null (ringen), er terskelen: så mange behandlingsuker per år må "
         "lokaliteten ha i åpen merd før strategien blir billigere."),
        (fig_treatment_weeks(runs), "Kostnad mot behandlingsuker i syklusen",
         "Som figuren over, men vannrett står antall uker åpen merd faktisk behandlet i den simulerte syklusen hos case-lokaliteten "
         "(fra utsett til slakt), ikke per år. Loddrett: strategiens kostnad per kg sløyd minus åpen merd i samme lånte syklus. "
         "Under null er strategien billigere. Linjene er tilpasset per case-syklus."),
        (fig_thresholds(runs), "Terskel per lokalitet",
         "Prikken er terskelen: behandlingsuker per år i åpen merd der strategien blir like billig per kg som åpen merd. Ligger lokalitetens behandlingsuker "
         "til høyre for prikken, lønner strategien seg. Grått felt: hvor mye lus de lånte syklusene hadde (10–90 %). Svart strek: case-lokalitetens egen syklus. "
         "Den tynne linjen rundt prikken viser usikkerheten. «Never ≤ 15» betyr at strategien ikke ble billigere i noen av de lusesituasjonene vi har sett."),
        (fig_conditions(runs, model), "Hvilke steder har så mye lus?",
         "Den svarte kurven er kapittel 5: hvor mange behandlingsuker et ellers typisk sted forventes å trenge, etter temperatur (venstre) og "
         "saltholdighet (høyre). De stiplede linjene er tersklene (median over case-lokalitetene). Der kurven krysser en terskel (prikken), er stedet "
         "varmt eller salt nok til at strategien lønner seg. Ligger terskelen under hele kurven, lønner strategien seg nesten overalt; ligger den over, "
         "nesten ingen steder. Grått felt: der 80 % av lokalitetene ligger."),
        (fig_distribution(runs), "Hvor ofte vinner strategien?",
         "Forskjell i kostnad per kg mot åpen merd i hver lånte syklus. Til venstre for null er strategien billigere. Boksen er den midtre halvdelen av "
         "syklusene; ruten er case-lokalitetens egen syklus."),
        (fig_items(case), "Hvor kommer forskjellen fra?",
         "Forskjell mot åpen merd per kostnadspost, kr per kg sløyd, i typiske og dårlige lusesykluser. Til venstre er strategien billigere på posten "
         "(for eksempel færre behandlinger), til høyre dyrere (for eksempel kapital)."),
        (fig_assumptions(runs), "Tåler tersklene andre antakelser?",
         "Terskelen når vi endrer det vi har antatt om hvor godt strategiene beskytter mot lus og hvor mange fisk som dør i semi-lukket. "
         "Flytter prikkene seg lite, er funnet robust. «Never»: ikke billigere i noen lånt syklus."),
        (fig_tornado(case), "Hvilke kostnader betyr mest?",
         "Hvor mye forskjellen mot åpen merd (median, kr per kg) endres når én kostnad endres. Blå: strategien kommer bedre ut; oransje: dårligere."),
        (fig_scenarios(runs), "Fra verste til beste tilfelle",
         "Median forskjell mot åpen merd, kr per kg, når alle kostnadene går samme vei: lavt eller høyt kostnadsnivå, og alt i strategiens favør eller mot den."),
        (fig_investment(runs), "Hvor mye kan anlegget koste?",
         "Høyeste investering der strategien er like billig per kg som åpen merd, i gode til svært dårlige lusesykluser. Stiplet: dagens investering. "
         "Ligger prikkene til høyre for den stiplede linjen, kan anlegget koste mer enn i dag og fortsatt lønne seg."),
    ]
    rule = runs[0]["rule"]
    cards = "".join(f"<section class='card'><h2>{html.escape(t)}</h2><p class='note'>{html.escape(c)}</p>"
                    f"<img src='{p}' alt='{html.escape(t)}'></section>" for p, t, c in figs)
    page = f"""<!doctype html><html lang="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Partiell budsjetteringsmodell</title><style>
:root {{ --bg:#f4f5f2; --surface:#fff; --ink:#161614; --muted:#5e5d58; --line:#dddcd6; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#121311; --surface:#1b1c1a; --ink:#ecebe6; --muted:#a3a29b; --line:#34352f; }} }}
:root[data-theme="dark"] {{ --bg:#121311; --surface:#1b1c1a; --ink:#ecebe6; --muted:#a3a29b; --line:#34352f; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 system-ui, sans-serif; }}
main {{ max-width:1100px; margin:0 auto; padding:16px; }} h1 {{ margin:8px 0 2px; }}
.card {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin:16px 0; }}
.card h2 {{ margin:0 0 6px; font-size:18px; }} .note {{ color:var(--muted); font-size:13.5px; margin:0 0 12px; }}
img {{ max-width:100%; background:#fff; border-radius:6px; }} table {{ border-collapse:collapse; width:100%; font-size:13.5px; }}
th, td {{ border-top:1px solid var(--line); padding:7px 9px; text-align:right; vertical-align:top; }} th:first-child, td:first-child {{ text-align:left; }}
.sub {{ display:block; color:var(--muted); font-size:12px; }} .wrap {{ overflow-x:auto; }}
</style></head><body><main>
<h1>Partiell budsjetteringsmodell</h1><p class="note">{len(runs)} case-sykluser · laget {datetime.now():%d.%m.%Y %H:%M} · figurene ligger som PNG og PDF i outputs/partial_budget_model/figures · <a href="biology.html">biologi per strategi →</a></p>
<section class="card"><h2>Spørsmålet</h2><p class="note"><b>Hvor mye lus må en lokalitet ha før det lønner seg å bytte fra åpen merd til en annen strategi?</b> Lus måles i behandlingsuker per år: uker med minst én avlusing, per år med fisk i sjøen, slik kapittel 5 måler det. For hver strategi finner vi en <b>terskel</b>: har lokaliteten flere behandlingsuker enn terskelen i åpen merd, blir strategien billigere per kg. Med kapittel 5 kan terskelen oversettes til hvor varmt eller salt et sted må være for å nå den.</p>
<p class="note"><b>Slik er det regnet:</b> hver case-lokalitet beholder sin egen temperatur per dybde, vekst og kapasitet. Bare lusebehandlingene lånes fra ekte sykluser med åpen merd i samme produksjonsområde og sesong, 7–131 per case. Hver strategi kjøres med hver lånte syklus og sammenlignes med åpen merd i samme syklus. Kostnaden måles som LCOP: alle kostnader i syklusen delt på kg sløyd fisk, i nåverdi. ΔLCOP er strategi minus åpen merd; negativ betyr billigere. Alle slakter hele kohorten ved {rule['harvest_weight_kg']:g} kg (overføring ved {rule['transfer_weight_g']} g), med 50 døgngrader faste før slakt, grunndødelighet 4,48 per 1 000 per måned og lisens som alternativkost ({runs[0]['settings']['mtb_price']:,} kr per tonne MTB × rente).</p></section>
<section class="card"><h2>Tersklene</h2><p class="note">Så mange behandlingsuker per år må lokaliteten ha i åpen merd før strategien blir billigere per kg (fet), med usikkerhet i parentes. Under står temperaturen der et ellers typisk sted forventes å ha så mange behandlingsuker (kapittel 5, tabell 5.4): varmere enn det, og strategien lønner seg trolig. «Aldri billigere» betyr at strategien ikke slo åpen merd i noen av de lusesituasjonene vi har sett. Lokalitetens egne behandlingsuker står under navnet, til sammenligning.</p><div class="wrap">{threshold_table(runs, model)}</div></section>
{cards}
</main></body></html>"""
    PAGE.write_text(page, encoding="utf-8")
    print(f"Page: {PAGE}")
    print(f"Figures: {FIG_DIR} ({len(figs)})")


if __name__ == "__main__":
    main()
