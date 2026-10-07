"""
Thesis figures for the RQ1 estimates. Reads only what `rq1_estimate.py` wrote;
fits nothing and recomputes nothing except the M1 linear temperature curve
drawn beside the spline for comparison.

Figures (output/figures/rq1/, each as PDF for the thesis and PNG for review):
    fig_rq1_1_core_forest       M1 against M2 (production-area FE), both outcomes
    fig_rq1_2_depth_ladder      M3a against M3b on the identical depth sample
    fig_rq1_3_nytek_ladder      M4a, M4b, M4c on the identical NYTEK sample
    fig_rq1_4_temp_spline       R1 restricted cubic spline against the M1 line
    fig_rq1_5_robustness_treat  core terms across M1 and R1-R7, treatment weeks
    fig_rq1_6_robustness_lice   the same, adult-female lice level
    figures_manifest.json       matplotlib version and font, which the bytes depend on

Every value plotted is also in output/tables/rq1/, which is the table view of
these figures. Colour: categorical slots blue, orange, aqua in that fixed order
(validated for all-pairs colour-vision separation on white); aqua sits below 3:1
contrast, so every series also carries its own marker shape and a legend entry.
"""

from __future__ import annotations

import json
import platform
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TAB = ROOT / "output" / "tables" / "rq1"
FIG = ROOT / "output" / "figures" / "rq1"

# palette -- categorical slots in fixed order, then chrome and ink
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]
MARKERS = ["o", "s", "D"]
DEEMPH = "#52514e"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
BAND = "#ecebe6"
SURFACE = "#ffffff"

TERM_LABEL = {
    "temp": "Temperature, 3 m",
    "sal": "Salinity, 3 m",
    "log_curr": "Current speed, 3 m (log)",
    "log_nn": "Nearest-neighbour distance (log)",
    "kernel": "Neighbour-density index",
    "log_depth": "Measured depth (log)",
    "design_curr15": "NYTEK design current, 15 m",
    "design_hs": "NYTEK design wave height",
    "design_wind": "NYTEK design wind",
    "log1p_ice": "NYTEK design ice (log 1+)",
}
COLUMN_TITLE = {
    "temp": "Temperature,\n3 m",
    "sal": "Salinity,\n3 m",
    "log_curr": "Current speed,\n3 m (log)",
    "log_nn": "Nearest-neighbour\ndistance (log)",
    "kernel": "Neighbour-\ndensity index",
}
CORE = ["temp", "sal", "log_curr", "log_nn", "kernel"]
OUTCOME_LABEL = {"treat": "Recorded treatment weeks",
                 "lice": "Adult-female lice level"}

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
    "font.size": 8,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.linewidth": 0.8,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelcolor": INK2, "ytick.labelcolor": INK,
    "xtick.labelsize": 7.5, "ytick.labelsize": 8,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "pdf.fonttype": 42,
})


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def rr_ticks(lo: float, hi: float, max_n: int = 5) -> list[float]:
    """Clean rate-ratio ticks inside [lo, hi], always including 1 when in range."""
    for step in (0.05, 0.1, 0.2, 0.25, 0.5):
        t = np.round(np.arange(np.floor(lo / step) * step,
                               hi + step / 2, step), 2)
        t = [x for x in t if lo <= x <= hi and x > 0]
        if len(t) <= max_n:
            return t
    return [lo, 1.0, hi]


def style_rr_axis(ax, lo: float, hi: float, max_ticks: int = 5) -> None:
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ticks = rr_ticks(lo, hi, max_ticks)
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels([f"{t:g}" for t in ticks])
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.axvline(1.0, color=MUTED, linewidth=0.9, zorder=1)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", length=3, width=0.6)


def limits(values: list[float], pad: float = 0.04) -> tuple[float, float]:
    lo = min(min(values), 1.0)
    hi = max(max(values), 1.0)
    span = np.log(hi) - np.log(lo)
    return float(np.exp(np.log(lo) - pad - 0.06 * span)), \
        float(np.exp(np.log(hi) + pad + 0.06 * span))


def point(ax, y: float, r: pd.Series, i: int, color: str | None = None,
          marker: str | None = None, z: int = 3) -> None:
    c = color or SERIES[i]
    ax.plot([r["lo_sd"], r["hi_sd"]], [y, y], color=c, linewidth=1.6,
            solid_capstyle="round", zorder=z)
    ax.plot(r["rr_sd"], y, marker=marker or MARKERS[i], markersize=5.5,
            color=c, markeredgecolor=SURFACE, markeredgewidth=1.0, zorder=z + 1)


def title(ax, text: str, sub: str) -> None:
    ax.set_title(text, loc="left", fontsize=9, color=INK, fontweight="semibold",
                 pad=6 + 10 * (sub.count("\n") + 1))
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=7.5, color=INK2,
            va="bottom", ha="left")


def save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight",
                metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight",
                metadata={"Software": None})
    plt.close(fig)
    print(f"  {name}")


def nlab(diag: pd.DataFrame, model: str, outcome: str) -> str:
    r = diag[(diag["model"] == model) & (diag["outcome"] == outcome)].iloc[0]
    return f"N = {int(r['n']):,} locality-years\n{int(r['n_localities'])} localities"


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------
def ladder(coefs: pd.DataFrame, diag: pd.DataFrame, models: list[str],
           names: list[str], terms: list[str], band_model: str | None,
           sample_note: str, name: str, height: float,
           holm: pd.DataFrame | None = None) -> None:
    """Forest plot: one row per term, one offset series per model, two panels."""
    fig, axes = plt.subplots(1, 2, figsize=(6.4, height), sharey=True)
    k = len(models)
    offs = np.linspace(-0.22, 0.22, k) if k > 1 else [0.0]
    for ax, outcome in zip(axes, ("treat", "lice")):
        c = coefs[coefs["outcome"] == outcome]
        vals = c[c["model"].isin(models + ([band_model] if band_model else []))
                 & c["term"].isin(terms)]
        lo, hi = limits(list(vals["lo_sd"]) + list(vals["hi_sd"]))
        for j, term in enumerate(terms):
            y = len(terms) - 1 - j
            if band_model:
                b = c[(c["model"] == band_model) & (c["term"] == term)]
                if len(b):
                    ax.fill_betweenx([y - 0.36, y + 0.36], b["lo_sd"].iloc[0],
                                     b["hi_sd"].iloc[0], color=BAND, linewidth=0,
                                     zorder=0)
            for i, m in enumerate(models):
                r = c[(c["model"] == m) & (c["term"] == term)]
                if len(r):
                    # first series on top, as the legend reads
                    point(ax, y - offs[i], r.iloc[0], i)
        style_rr_axis(ax, lo, hi)
        ax.set_ylim(-0.6, len(terms) - 0.4)
        ax.set_yticks(range(len(terms)))
        ax.set_yticklabels([TERM_LABEL[t] for t in reversed(terms)])
        ax.set_xlabel("Rate ratio per 1 SD increase (log scale)", fontsize=7.5)
        title(ax, OUTCOME_LABEL[outcome], f"{nlab(diag, models[0], outcome)}{sample_note}")
        if holm is not None:
            h = holm[holm["outcome"] == outcome].set_index("term")
            ax.text(1.03, 1.0, "Holm p\n(M1)", transform=ax.transAxes,
                    fontsize=7, color=INK2, ha="left", va="bottom")
            for j, term in enumerate(terms):
                p = h.loc[term, "p_holm"]
                s = "<0.001" if p < 0.001 else f"{p:.3f}"
                ax.text(1.03, len(terms) - 1 - j, s, fontsize=7.5, color=INK,
                        ha="left", va="center",
                        transform=ax.get_yaxis_transform())
    handles = [Line2D([], [], color=SERIES[i], marker=MARKERS[i], linewidth=1.6,
                      markersize=5.5, markeredgecolor=SURFACE, label=names[i])
               for i in range(k)]
    if band_model:
        handles.append(Patch(color=BAND, label="M1 primary, full sample, 95% CI"))
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0),
               ncol=min(len(handles), 2), frameon=False, fontsize=7.5,
               handlelength=2.2, columnspacing=1.6, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.88 if len(handles) > 2 else 0.92),
                     w_pad=4.5 if holm is not None else 2.0)
    save(fig, name)


def spline_figure(coefs: pd.DataFrame, curve: pd.DataFrame, knots: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.9), sharey=True)
    for ax, outcome in zip(axes, ("treat", "lice")):
        cv = curve[curve["outcome"] == outcome]
        kn = knots[outcome]
        ref = kn[1]                      # middle knot = M1 median, the curve's reference
        b = coefs[(coefs["model"] == "M1_primary_national")
                  & (coefs["outcome"] == outcome) & (coefs["term"] == "temp")].iloc[0]
        nl = coefs[(coefs["model"] == "R1_temp_spline") & (coefs["outcome"] == outcome)
                   & (coefs["term"] == "temp_rcs_nl")].iloc[0]
        ax.fill_between(cv["temp"], cv["lo"], cv["hi"], color=SERIES[0], alpha=0.12,
                        linewidth=0, zorder=1)
        ax.plot(cv["temp"], cv["rr"], color=SERIES[0], linewidth=2.0,
                solid_capstyle="round", zorder=3)
        ax.plot(cv["temp"], np.exp(b["beta"] * (cv["temp"] - ref)), color=SERIES[1],
                linewidth=1.6, solid_capstyle="round", zorder=2)
        ax.plot(ref, 1.0, "o", color=INK2, markersize=4, markeredgecolor=SURFACE,
                markeredgewidth=1.0, zorder=4)
        ax.set_yscale("log")
        ax.set_ylim(0.36, 1.45)
        yt = [0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.4]
        ax.yaxis.set_major_locator(FixedLocator(yt))
        ax.yaxis.set_minor_locator(NullLocator())
        ax.set_yticklabels([f"{t:g}" for t in yt])
        ax.axhline(1.0, color=MUTED, linewidth=0.9, zorder=1)
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="y", length=0, labelcolor=INK2)
        ax.tick_params(axis="x", length=3, width=0.6)
        for k in kn:
            ax.plot(k, 0.36, marker="^", color=MUTED, markersize=5, clip_on=False,
                    zorder=5)
        ax.set_xlabel("Mean temperature at 3 m, weeks 1-40 (°C)", fontsize=7.5)
        p = nl["p"]
        title(ax, OUTCOME_LABEL[outcome],
              f"Nonlinear spline term p {'< 0.001' if p < 0.001 else f'= {p:.3f}'}"
              f" (not confirmatory)")
    axes[0].set_ylabel(f"Rate ratio relative to {knots['treat'][1]:.1f} °C (log scale)",
                       fontsize=7.5)
    handles = [
        Line2D([], [], color=SERIES[0], linewidth=2.0, label="R1 restricted cubic spline"),
        Patch(color=SERIES[0], alpha=0.12, label="R1 95% CI"),
        Line2D([], [], color=SERIES[1], linewidth=1.6, label="M1 linear"),
        Line2D([], [], color=MUTED, marker="^", linestyle="none", markersize=5,
               label="Knots (10th, 50th, 90th pct)"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=4,
               frameon=False, fontsize=7.5, handlelength=2.0, columnspacing=1.4,
               labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.9), w_pad=2.0)
    save(fig, "fig_rq1_4_temp_spline")


def robustness_figure(coefs: pd.DataFrame, diag: pd.DataFrame, outcome: str,
                      name: str) -> None:
    rows = [("M1_primary_national", "M1 primary"),
            ("R1_temp_spline", "R1 temperature spline"),
            ("R2_stratification", "R2 stratification for salinity"),
            ("R3_estimator", "R3 NB2" if outcome == "treat" else "R3 unweighted QML"),
            ("R4_excl_special_purpose", "R4 excl. special-purpose"),
            ("R5_exposure_ge4", "R5 exposure ≥ 4 weeks"),
            ("R5_exposure_ge13", "R5 exposure ≥ 13 weeks"),
            ("R5_exposure_ge26", "R5 exposure ≥ 26 weeks")]
    if outcome == "treat":
        rows += [("R6_period_2021_2023", "R6 2021-2023"),
                 ("R6_period_2024_2025", "R6 2024-2025")]
    rows += [("R7_conley50", "R7 Conley 50 km SE")]
    c = coefs[coefs["outcome"] == outcome]
    fig, axes = plt.subplots(1, 5, figsize=(6.4, 0.24 * len(rows) + 1.1), sharey=True)
    n = len(rows)
    for ax, term in zip(axes, CORE):
        ct = c[c["term"] == term]
        vals = ct[ct["model"].isin([m for m, _ in rows])]
        lo, hi = limits(list(vals["lo_sd"]) + list(vals["hi_sd"]), pad=0.02)
        m1 = ct[ct["model"] == "M1_primary_national"].iloc[0]
        ax.fill_betweenx([-0.6, n - 0.4], m1["lo_sd"], m1["hi_sd"], color=SERIES[0],
                         alpha=0.10, linewidth=0, zorder=0)
        for j, (m, _) in enumerate(rows):
            y = n - 1 - j
            r = ct[ct["model"] == m]
            if len(r):
                primary = m == "M1_primary_national"
                point(ax, y, r.iloc[0], 0, color=SERIES[0] if primary else DEEMPH,
                      marker="o")
            else:
                note = {"R1_temp_spline": "see Fig. 4",
                        "R2_stratification": "replaced"}.get(m, "")
                ax.text(np.sqrt(lo * hi), y, note, fontsize=6.5, color=MUTED,
                        ha="center", va="center")
        style_rr_axis(ax, lo, hi, max_ticks=3)
        ax.set_ylim(-0.6, n - 0.4)
        ax.set_title(COLUMN_TITLE[term], fontsize=7.5, color=INK, loc="left")
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels([lab for _, lab in reversed(rows)])
    n1 = nlab(diag, "M1_primary_national", outcome).replace("\n", ", ")
    axes[2].set_xlabel("Rate ratio per 1 SD increase (log scale)", fontsize=7.5)
    fig.suptitle(f"{OUTCOME_LABEL[outcome]}: pre-specified robustness "
                 f"(M1: {n1})", x=0.0, ha="left", fontsize=9, color=INK,
                 fontweight="semibold")
    handles = [Line2D([], [], color=SERIES[0], marker="o", linewidth=1.6,
                      markersize=5.5, markeredgecolor=SURFACE, label="M1 primary"),
               Patch(color=SERIES[0], alpha=0.10, label="M1 95% CI"),
               Line2D([], [], color=DEEMPH, marker="o", linewidth=1.6, markersize=5.5,
                      markeredgecolor=SURFACE, label="Robustness specification")]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 0.0), ncol=3,
               frameon=False, fontsize=7.5, labelcolor=INK)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97), w_pad=0.8)
    save(fig, name)


def main() -> None:
    coefs = pd.read_csv(TAB / "coefficients_long.csv")
    diag = pd.read_csv(TAB / "model_diagnostics.csv")
    holm = pd.read_csv(TAB / "holm.csv")
    curve = pd.read_csv(TAB / "spline_curve.csv")
    manifest = json.loads((TAB / "estimation_manifest.json").read_text(encoding="utf-8"))
    print(f"RQ1 figures from specification fingerprint {manifest['spec_fingerprint']}")

    ladder(coefs, diag, ["M1_primary_national", "M2_po_fe"],
           ["M1 primary national (year FE)",
            "M2 + production-area FE (within-area estimand)"],
           CORE, None, "", "fig_rq1_1_core_forest", 3.0, holm=holm)
    ladder(coefs, diag, ["M3a_depth_core", "M3b_depth_augmented"],
           ["M3a core, depth sample", "M3b core + depth, depth sample"],
           CORE + ["log_depth"], "M1_primary_national", ", depth sample",
           "fig_rq1_2_depth_ladder", 3.4)
    ladder(coefs, diag, ["M4a_nytek_core", "M4b_nytek_core_depth", "M4c_nytek_enriched"],
           ["M4a core", "M4b core + depth", "M4c core + depth + NYTEK"],
           CORE + ["log_depth", "design_curr15", "design_hs", "design_wind",
                   "log1p_ice"],
           "M1_primary_national", ", NYTEK sample", "fig_rq1_3_nytek_ladder", 4.8)
    spline_figure(coefs, curve, manifest["spline_knots"])
    robustness_figure(coefs, diag, "treat", "fig_rq1_5_robustness_treat")
    robustness_figure(coefs, diag, "lice", "fig_rq1_6_robustness_lice")

    # figure bytes depend on the matplotlib version and the font actually found
    # a list: a bare string is parsed as a fontconfig pattern and "-" breaks it
    font = font_manager.findfont(font_manager.FontProperties(family=["sans-serif"]))
    (FIG / "figures_manifest.json").write_text(json.dumps(dict(
        spec_fingerprint=manifest["spec_fingerprint"],
        estimation_commit=manifest["estimation_commit"],
        python=platform.python_version(),
        matplotlib=matplotlib.__version__,
        font=Path(font).name,
    ), indent=2), encoding="utf-8")
    print(f"Wrote {FIG.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
