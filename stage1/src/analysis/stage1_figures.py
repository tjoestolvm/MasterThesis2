"""
Stage 1 results in the outcomes' own units, for readers.

Rate ratios per unit are hard to compare (is 1 deg C a lot? one 'farm-equivalent'?).
Here the fitted models predict burden for realistic localities instead:

  typical locality   every characteristic at its sample median, year effects averaged
  low / high         one characteristic at its 10th / 90th sample percentile, the others typical

Treatment burden is shown as treatment weeks per year with fish all year (52 weeks),
lice as adult female lice per fish. 95% intervals come from 2,000 draws of the
coefficients from their estimated (cluster-robust) distribution.

Writes:
  output/tables/stage1/effects_low_high.csv|tex
  output/figures/stage1/effects_low_high.pdf|png   dumbbell: low vs high locality
  output/figures/stage1/effect_curves.pdf|png      predicted burden across each range
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.analysis import stage1_model as M

DRAWS = 2000
SEED = 20261007
UNITS = {"treat": ("Treatment weeks per year", 52.0), "lice": ("Adult female lice per fish", 1.0)}
SHORT = {"temp": "Temperature", "sal": "Salinity", "curr_log2": "Current speed", "kernel_active": "Neighbour density"}
INK, MUTED, LINE, ACCENT = "#1f1f1d", "#6b6a64", "#c9c7c0", "#2a78d6"


def show(term: str, v: float) -> str:
    """A characteristic's value in readable units."""
    if term == "temp":
        return f"{v:.1f} °C"
    if term == "sal":
        return f"{v:.1f}"
    if term == "curr_log2":
        return f"{100 * 2 ** v:.0f} cm/s"
    return f"{v:.1f}"


class Fitted:
    """A fitted outcome model that predicts for chosen characteristic values."""

    def __init__(self, t: pd.DataFrame, outcome: str):
        self.d = t[M.sample(t, outcome)]
        self.res = M.fit(self.d, outcome, list(M.PREDICTORS))
        self.terms = list(M.PREDICTORS)
        self.scale = UNITS[outcome][1]
        rng = np.random.default_rng(SEED)
        self.draws = pd.DataFrame(rng.multivariate_normal(self.res.params, self.res.cov_params(), DRAWS),
                                  columns=self.res.params.index)

    def predict(self, params: pd.DataFrame | pd.Series, x: dict) -> np.ndarray:
        p = params if isinstance(params, pd.DataFrame) else params.to_frame().T
        years = [c for c in p.columns if c.startswith("year_")]
        level = np.exp(p[years]).sum(axis=1).add(1).div(len(years) + 1)   # average year effect
        eta = p["const"] + sum(p[k] * x[k] for k in self.terms)
        return (np.exp(eta) * level * self.scale).to_numpy()

    def typical(self) -> dict:
        return {k: float(self.d[k].median()) for k in self.terms}


def low_high(fits: dict) -> pd.DataFrame:
    rows = []
    for outcome, f in fits.items():
        base = f.typical()
        for k in f.terms:
            lo, hi = f.d[k].quantile([.1, .9])
            x0, x1 = {**base, k: lo}, {**base, k: hi}
            diff = f.predict(f.draws, x1) - f.predict(f.draws, x0)
            rows.append(dict(outcome=outcome, term=k, low_value=lo, high_value=hi,
                             low=f.predict(f.res.params, x0)[0], high=f.predict(f.res.params, x1)[0],
                             typical=f.predict(f.res.params, base)[0],
                             diff_ci_low=np.percentile(diff, 2.5), diff_ci_high=np.percentile(diff, 97.5)))
    out = pd.DataFrame(rows)
    out["difference"] = out["high"] - out["low"]
    return out


def table(e: pd.DataFrame) -> str:
    lines = [r"\begin{table}[H]", r"\centering",
             r"\caption{Predicted lice burden at a locality that is low or high on one characteristic "
             r"(10th and 90th percentile) and typical (median) on the others. Treatment weeks are per year "
             r"with fish all year. 95\% intervals for the difference.}",
             r"\label{tab:s1-effects}", r"\small", r"\begin{tabular}{llccc}", r"\hline",
             r"Characteristic & Low $\rightarrow$ high & Low & High & Difference [95\% CI] \\", r"\hline"]
    for outcome, (label, _) in UNITS.items():
        g = e[e.outcome == outcome]
        dec = 1 if outcome == "treat" else 3
        lines.append(rf"\multicolumn{{5}}{{l}}{{\emph{{{label}}}}} \\")
        for r in g.itertuples():
            rng = f"{show(r.term, r.low_value)} $\\rightarrow$ {show(r.term, r.high_value)}".replace("°C", r"\textdegree C")
            lines.append(f"{SHORT[r.term]} & {rng} & {r.low:.{dec}f} & {r.high:.{dec}f} & "
                         f"{r.difference:+.{dec}f} [{r.diff_ci_low:+.{dec}f}, {r.diff_ci_high:+.{dec}f}] \\\\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def dumbbell(e: pd.DataFrame, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9), sharey=True, gridspec_kw=dict(wspace=.08))
    for ax, (outcome, (label, _)) in zip(axes, UNITS.items()):
        g = e[e.outcome == outcome].iloc[::-1]
        top = g[["low", "high"]].to_numpy().max()
        for i, r in enumerate(g.itertuples()):
            ax.plot([r.low, r.high], [i, i], color=LINE, lw=3, solid_capstyle="round", zorder=1)
            ax.scatter(r.low, i, s=40, facecolor="white", edgecolor=ACCENT, lw=1.5, zorder=3,
                       label="Low (10th percentile)" if i == 0 else None)
            ax.scatter(r.high, i, s=40, color=ACCENT, zorder=3, label="High (90th percentile)" if i == 0 else None)
            # value of the characteristic beside each point: low to the left, high to the right
            ax.annotate(show(r.term, r.low_value), (r.low, i), xytext=(-7, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=7, color=MUTED)
            ax.annotate(show(r.term, r.high_value), (r.high, i), xytext=(7, 0), textcoords="offset points",
                        ha="left", va="center", fontsize=7, color=MUTED)
        typical = g["typical"].iloc[0]
        ax.axvline(typical, color=MUTED, lw=.8, ls=":", zorder=0)
        ax.annotate("typical locality", (typical, len(g) - .5), ha="center", va="bottom", fontsize=7, color=MUTED)
        ax.set_yticks(np.arange(len(g)), [SHORT[k] for k in g["term"]], fontsize=8.5)
        ax.set_ylim(-.6, len(g) - .1)
        ax.set_xlim(0, top * 1.3)
        ax.set_xlabel(label, fontsize=8.5)
        ax.tick_params(axis="x", labelsize=8)
        ax.tick_params(axis="y", length=0)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="x", color="#ecebe6", lw=.6)
        ax.set_axisbelow(True)
    axes[0].legend(loc="upper center", bbox_to_anchor=(1.04, -.24), ncol=2, frameon=False, fontsize=8)
    fig.subplots_adjust(left=.17, right=.98, top=.92, bottom=.3)
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)


def curves(fits: dict, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    terms = list(M.PREDICTORS)
    fig, axes = plt.subplots(2, 4, figsize=(7.6, 3.9), sharey="row")
    for row, (outcome, f) in enumerate(fits.items()):
        base = f.typical()
        for col, k in enumerate(terms):
            ax = axes[row, col]
            lo, hi = f.d[k].quantile([.01, .99])
            grid = np.linspace(lo, hi, 40)
            sims = np.array([f.predict(f.draws, {**base, k: v}) for v in grid])
            ax.fill_between(grid, np.percentile(sims, 2.5, axis=1), np.percentile(sims, 97.5, axis=1),
                            color=ACCENT, alpha=.18, lw=0)
            ax.plot(grid, [f.predict(f.res.params, {**base, k: v})[0] for v in grid], color=ACCENT, lw=1.6)
            p10, p90 = f.d[k].quantile([.1, .9])
            ax.axvspan(p10, p90, color="#f1f0ec", zorder=0, lw=0)   # where 80% of localities lie
            if k == "curr_log2":
                ticks = [v for v in np.log2([.02, .05, .1, .2]) if lo <= v <= hi]
                ax.set_xticks(ticks, [f"{100 * 2 ** v:.0f}" for v in ticks])
            ax.set_xlabel({"temp": "Temperature (°C)", "sal": "Salinity", "curr_log2": "Current (cm/s)",
                           "kernel_active": "Neighbour density"}[k], fontsize=8)
            ax.tick_params(labelsize=7.5)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
            ax.set_ylim(bottom=0)
            if col == 0:
                ax.set_ylabel(UNITS[outcome][0].replace(" per ", "\nper "), fontsize=8)
    fig.tight_layout()
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)


def main() -> None:
    t = M.assemble()
    fits = {o: Fitted(t, o) for o in M.OUTCOMES}
    e = low_high(fits)
    e.round(4).to_csv(M.TABLES / "effects_low_high.csv", index=False)
    (M.TABLES / "effects_low_high.tex").write_text(table(e), encoding="utf-8")
    dumbbell(e, M.FIGURES / "effects_low_high")
    curves(fits, M.FIGURES / "effect_curves")
    print(e[["outcome", "term", "low", "high", "difference", "diff_ci_low", "diff_ci_high"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
