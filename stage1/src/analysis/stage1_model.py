"""
Stage 1 model (revision of 2026-10-07): lice-related burden under conventional farming.

One model per outcome, locality i in year t, with year effects alpha_t:

  Treatment weeks  T_it ~ Poisson-type,  E[T_it] = F_it * exp(alpha_t + x_it' beta)
                   F_it = weeks with fish reported (exposure, enters as offset)
  Adult female lice S_it = L_it * C_it, the sum of the weekly mean counts over the
                   C_it counted weeks:  E[S_it] = C_it * exp(alpha_t + x_it' beta)
                   (same estimates as a model of the yearly mean L_it weighted by C_it)

x_it: temperature (deg C, 3 m, weeks 1-40), salinity (3 m, weeks 1-40),
log2 mean current speed (3 m, 2021-2024), and neighbour density (distance-weighted
number of farms holding fish that year). exp(beta) is a rate ratio: the factor by
which expected burden changes per unit of x.

Estimated by Poisson pseudo-maximum likelihood (consistent under over-dispersion).
Standard errors are clustered by geographic cell (0.5 deg latitude x 1 deg
longitude), which allows correlation between nearby localities and within a
locality across years.

Sample: the RQ1 base sample (in population, fish reported, covariates present)
minus localities that are not conventional open-net production
(data/processed/nonconventional_sites.csv, tiers 1-2).

Robustness checks, one change at a time:
  R1  treatment weeks recorded only as 'other treatment' (2024-25) removed
  R2  latitude added
  R3  cleaner-fish stocking in the year (indicator) added; conditional on
      management, not a causal effect of cleaner fish

Writes output/tables/stage1/*.csv|*.tex and output/figures/stage1/rate_ratios.pdf|png.
The original pre-registered analysis (rq1_estimate.py, v1.0) is unchanged.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.analysis import rq1_estimate as E

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TABLES = ROOT / "output" / "tables" / "stage1"
FIGURES = ROOT / "output" / "figures" / "stage1"
CELL_LAT, CELL_LON = 0.5, 1.0
Z = 1.959963984540054

PREDICTORS = {  # column: label used in tables
    "temp": "Temperature (per 1 °C)",
    "sal": "Salinity (per 1 unit)",
    "curr_log2": "Current speed (per doubling)",
    "kernel_active": "Neighbour density (per farm-equivalent)",
}
EXTRA = {"lat": "Latitude (per 1°)", "cleaner_fish": "Cleaner fish stocked (yes/no)"}
OUTCOMES = {
    "treat": dict(label="Treatment weeks", y="n_trtrec_weeks_fish", exposure="n_weeks_fish_reported",
                  eligible="eligible_burden_rate"),
    "lice": dict(label="Adult female lice", y="lice_af_sum_counted", exposure="n_weeks_lice_counted",
                 eligible="eligible_lice_level"),
}
EXTRA_INPUTS = ["active_neighbours.csv", "other_only_treatments.csv", "rensefisk_site_year.csv",
                "nonconventional_sites.csv"]


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(PROC / name, encoding="utf-8-sig")


def assemble() -> pd.DataFrame:
    t = E.assemble()
    key = ["site_nr", "iso_year"]
    t = (t.merge(read("active_neighbours.csv")[[*key, "nbr_kernel_active"]], on=key, how="left",
                 validate="one_to_one")
          .merge(read("other_only_treatments.csv"), on=key, how="left", validate="one_to_one")
          .merge(read("rensefisk_site_year.csv")[[*key, "rf_stocked_any"]], on=key, how="left",
                 validate="one_to_one"))
    t["kernel_active"] = t["nbr_kernel_active"]
    t["curr_log2"] = t["log_curr"] / np.log(2)
    t["lice_af_sum_counted"] = t["lice_af_mean_counted"] * t["n_weeks_lice_counted"]
    t["n_trtrec_weeks_other_only"] = t["n_trtrec_weeks_other_only"].fillna(0)
    # A locality-year without a stocking record stocked no cleaner fish.
    t["cleaner_fish"] = t["rf_stocked_any"].map({True: 1.0, "True": 1.0}).fillna(0.0)
    noncon = read("nonconventional_sites.csv")
    t["nonconventional"] = t["site_nr"].isin(noncon.loc[noncon["excluded"], "site_nr"])
    t["cell"] = (np.floor(t["lat"] / CELL_LAT).astype("Int64").astype(str) + "_"
                 + np.floor(t["lon"] / CELL_LON).astype("Int64").astype(str))
    return t


def sample(t: pd.DataFrame, outcome: str) -> pd.Series:
    o = OUTCOMES[outcome]
    return (E.strict_bool(t[o["eligible"]], o["eligible"])
            & t[list(PREDICTORS)].notna().all(axis=1) & t["lat"].notna()
            & ~t["nonconventional"])


def fit(d: pd.DataFrame, outcome: str, terms: list[str], y: str | None = None):
    o = OUTCOMES[outcome]
    X = pd.concat([d[terms].astype(float),
                   pd.get_dummies(d["iso_year"], prefix="year", drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X)
    groups = pd.factorize(d["cell"])[0]
    m = sm.GLM(d[y or o["y"]].astype(float), X, family=sm.families.Poisson(),
               offset=np.log(d[o["exposure"]].astype(float)))
    return m.fit(cov_type="cluster", cov_kwds={"groups": groups})


def rate_ratios(res, terms: list[str]) -> pd.DataFrame:
    b, se = res.params[terms], res.bse[terms]
    return pd.DataFrame({"term": terms, "rate_ratio": np.exp(b), "ci_low": np.exp(b - Z * se),
                         "ci_high": np.exp(b + Z * se), "p_value": res.pvalues[terms]})


def models(t: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    base = list(PREDICTORS)
    specs = [("Main", base, None), ("R1 excl. 'other' weeks", base, "other"),
             ("R2 + latitude", [*base, "lat"], None), ("R3 + cleaner fish", [*base, "cleaner_fish"], None)]
    rows, info = [], {}
    for outcome in OUTCOMES:
        d = t[sample(t, outcome)].copy()
        for name, terms, variant in specs:
            y = None
            if variant == "other":
                if outcome != "treat":
                    continue
                d["_y"] = d["n_trtrec_weeks_fish"] - d["n_trtrec_weeks_other_only"]
                y = "_y"
            res = fit(d, outcome, terms, y)
            r = rate_ratios(res, terms).assign(outcome=outcome, model=name)
            rows.append(r)
            info[(outcome, name)] = dict(n=int(res.nobs), sites=int(d["site_nr"].nunique()),
                                         clusters=int(d["cell"].nunique()))
    return pd.concat(rows, ignore_index=True), info


def label(term: str) -> str:
    return {**PREDICTORS, **EXTRA}[term]


def fmt_rr(r) -> str:
    stars = "***" if r.p_value < .001 else "**" if r.p_value < .01 else "*" if r.p_value < .05 else ""
    return f"{r.rate_ratio:.3f}{stars} [{r.ci_low:.3f}, {r.ci_high:.3f}]"


def latex(df: pd.DataFrame, caption: str, label_: str, colspec: str) -> str:
    head = " & ".join(df.columns) + r" \\"
    body = "\n".join(" & ".join(str(v) for v in row) + r" \\" for row in df.itertuples(index=False))
    return "\n".join([r"\begin{table}[H]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label_}}}",
                      r"\small", rf"\begin{{tabular}}{{{colspec}}}", r"\hline", head, r"\hline", body,
                      r"\hline", r"\end{tabular}", r"\end{table}"]) + "\n"


def robustness_latex(results: pd.DataFrame) -> str:
    """Rate ratios with stars, one panel per outcome; confidence intervals are in robustness.csv."""
    models = ["Main", "R1 excl. 'other' weeks", "R2 + latitude", "R3 + cleaner fish"]
    lines = [r"\begin{table}[H]", r"\centering",
             r"\caption{Robustness checks: rate ratios. R1 removes treatment weeks recorded only as "
             r"`other treatment' (2024--25); R2 adds latitude; R3 adds cleaner-fish stocking. "
             r"Standard errors clustered by geographic cell. * p$<$0.05, ** p$<$0.01, *** p$<$0.001.}",
             r"\label{tab:s1-robustness}", r"\small", r"\begin{tabular}{lcccc}", r"\hline",
             r"Variable & Main & R1 & R2 & R3 \\", r"\hline"]
    for outcome, o in OUTCOMES.items():
        g = results[results.outcome == outcome]
        lines.append(rf"\multicolumn{{5}}{{l}}{{\emph{{{o['label']}}}}} \\")
        for term in [*PREDICTORS, *EXTRA]:
            cells = []
            for m in models:
                r = g[(g.model == m) & (g.term == term)]
                cells.append(fmt_rr(r.iloc[0]).split(" [")[0] if len(r) else "")
            if any(cells):
                lines.append(f"{label(term)} & " + " & ".join(cells) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def sample_flow(t: pd.DataFrame) -> pd.DataFrame:
    steps, m = [], pd.Series(True, index=t.index)
    for text, cond in [("Locality-years in the population (2021-2025)", m),
                       ("with fish reported at least one week", E.strict_bool(t["eligible_burden_rate"], "e")),
                       ("with all covariates", t[list(PREDICTORS)].notna().all(axis=1) & t["lat"].notna()),
                       ("excluding non-conventional production", ~t["nonconventional"])]:
        m = m & cond
        steps.append(dict(step=text, locality_years=int(m.sum()), localities=int(t.loc[m, "site_nr"].nunique())))
    return pd.DataFrame(steps)


def descriptives(t: pd.DataFrame) -> pd.DataFrame:
    d = t[sample(t, "treat")].assign(treat_rate=lambda x: x["n_trtrec_weeks_fish"] / x["n_weeks_fish_reported"],
                                      current=lambda x: np.exp(x["log_curr"]))
    cols = {"treat_rate": "Treatment weeks per fish week", "lice_af_mean_counted": "Adult female lice per fish",
            "n_weeks_fish_reported": "Weeks with fish", "temp": "Temperature (°C)", "sal": "Salinity",
            "current": "Current speed (m/s)", "kernel_active": "Neighbour density", "lat": "Latitude (°N)",
            "cleaner_fish": "Cleaner fish stocked (share)"}
    s = d[list(cols)].describe(percentiles=[.5]).T
    return (s[["mean", "std", "min", "50%", "max"]].rename(index=cols, columns={"50%": "median"})
              .reset_index(names="variable").round(3))


def figure(main: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
    for ax, (outcome, g) in zip(axes, main.groupby("outcome", sort=False)):
        g = g.set_index("term").loc[list(PREDICTORS)]
        y = np.arange(len(g))[::-1]
        ax.errorbar(g["rate_ratio"], y, xerr=[g["rate_ratio"] - g["ci_low"], g["ci_high"] - g["rate_ratio"]],
                    fmt="o", color="#2a78d6", ecolor="#2a78d6", capsize=2, ms=4, lw=1)
        ax.axvline(1, color="#8a8780", lw=.8, ls=":")
        ax.set_title(OUTCOMES[outcome]["label"], fontsize=9, loc="left")
        ax.set_yticks(y, [PREDICTORS[k] for k in g.index], fontsize=8)
        ax.set_xlabel("Rate ratio (95% CI)", fontsize=8)
        ax.tick_params(axis="x", labelsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path.with_suffix(".pdf"))
    fig.savefig(path.with_suffix(".png"), dpi=200)
    plt.close(fig)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    t = assemble()
    results, info = models(t)
    results.to_csv(TABLES / "rate_ratios_all.csv", index=False)

    flow = sample_flow(t)
    flow.to_csv(TABLES / "sample_flow.csv", index=False)
    (TABLES / "sample_flow.tex").write_text(latex(
        flow.rename(columns={"step": "Step", "locality_years": "Locality-years", "localities": "Localities"}),
        "Construction of the estimation sample.", "tab:s1-sample", "lrr"), encoding="utf-8")

    desc = descriptives(t)
    desc.to_csv(TABLES / "descriptives.csv", index=False)
    (TABLES / "descriptives.tex").write_text(latex(
        desc.rename(columns=str.capitalize).rename(columns={"Std": "SD"}),
        "Descriptive statistics, treatment-outcome sample.", "tab:s1-descriptives", "lrrrrr"), encoding="utf-8")

    main_rr = results[results.model == "Main"]
    wide = pd.DataFrame({"Variable": [PREDICTORS[k] for k in PREDICTORS]})
    for outcome, o in OUTCOMES.items():
        g = main_rr[main_rr.outcome == outcome].set_index("term")
        wide[o["label"]] = [fmt_rr(g.loc[k]) for k in PREDICTORS]
    n = {o: info[(o, "Main")] for o in OUTCOMES}
    wide.loc[len(wide)] = ["Locality-years / localities / clusters",
                           *[f"{n[o]['n']} / {n[o]['sites']} / {n[o]['clusters']}" for o in OUTCOMES]]
    wide.to_csv(TABLES / "main_results.csv", index=False)
    (TABLES / "main_results.tex").write_text(latex(
        wide, "Rate ratios with 95\\% confidence intervals. Poisson pseudo-maximum likelihood with year effects; "
              "standard errors clustered by geographic cell. * p<0.05, ** p<0.01, *** p<0.001.",
        "tab:s1-main", "lll"), encoding="utf-8")

    rob = results.copy()
    rob["cell"] = [fmt_rr(r) for r in rob.itertuples()]
    rob["Variable"] = rob["term"].map(label)
    robw = rob.pivot_table(index=["outcome", "Variable"], columns="model", values="cell", aggfunc="first",
                           sort=False).reset_index()
    robw["outcome"] = robw["outcome"].map({k: v["label"] for k, v in OUTCOMES.items()})
    robw = robw.rename(columns={"outcome": "Outcome"}).fillna("")
    robw.to_csv(TABLES / "robustness.csv", index=False)
    (TABLES / "robustness.tex").write_text(robustness_latex(results), encoding="utf-8")

    figure(main_rr, FIGURES / "rate_ratios")
    inputs = [*E.INPUTS.values(), *(PROC / f for f in EXTRA_INPUTS)]
    (TABLES / "manifest.json").write_text(json.dumps(dict(
        run_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        input_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
        models={f"{o}|{m}": v for (o, m), v in info.items()}), indent=2) + "\n", encoding="utf-8")
    print(flow.to_string(index=False))
    print(wide.to_string(index=False))


if __name__ == "__main__":
    main()
