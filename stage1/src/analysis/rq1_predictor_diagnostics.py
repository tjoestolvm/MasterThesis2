"""
Pre-estimation diagnostics for the RQ1 predictor set. **No outcome regression.**

Assembles the candidate predictor table from the built artefacts and reports
what the specification needs before any model is fitted:

1. complete-case coverage and sample size for each of the three pre-specified
   model levels (core national, physical-site augmented, NYTEK enriched);
2. correlations and variance inflation among the environmental predictors, so
   near-duplicate constructions of the same quantity are caught before they
   enter one model together;
3. standardized mean differences between included and excluded localities for
   the depth and NYTEK subsamples. SMDs, not p-values: a non-significant test is
   not evidence of balance, and |SMD| > 0.1 is flagged as a material imbalance.

VIFs regress predictors on each other; they never touch an outcome.

Writes:
    output/tables/rq1_coverage_by_level.csv
    output/tables/rq1_predictor_correlations.csv
    output/tables/rq1_predictor_vif.csv
    output/tables/rq1_subsample_smd.csv
    data/processed/rq1_predictor_table.csv   the assembled locality-year table
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TAB = ROOT / "output" / "tables"
SMD_FLAG = 0.10

# Predictor blocks, exactly as the three model levels are specified.
CORE = ["temp3_mean_w1_40", "sal3_mean_w1_40", "strat_s15_minus_s3_w1_40",
        "curr3_mean_clim", "log_nn_dist_km", "nbr_kernel"]
DEPTH = ["log_depth_median"]
NYTEK = ["current_15m_50y", "hs_wind_50y", "wind_50y", "ice_thickness_mm"]
OUTCOME_COLS = ["n_trtrec_weeks_fish", "n_weeks_fish_reported",
                "lice_af_mean_counted"]


def assemble() -> pd.DataFrame:
    b = pd.read_csv(PROC / "site_year_burden.csv", encoding="utf-8-sig")
    b = b[b["in_rq1_population"].astype(bool)]
    b = b[["site_nr", "iso_year", "production_area_id", "is_special_purpose",
           "eligible_burden_rate", "eligible_lice_level"] + OUTCOME_COLS]

    geo = pd.read_csv(PROC / "site_geography.csv", encoding="utf-8-sig")
    yr = pd.read_csv(PROC / "site_norkyst_year.csv", encoding="utf-8-sig")
    clim = pd.read_csv(PROC / "site_norkyst_clim.csv", encoding="utf-8-sig")
    dep = pd.read_csv(PROC / "site_depth.csv", encoding="utf-8-sig")
    ny = pd.read_csv(PROC / "nytek_sites.csv", encoding="utf-8-sig")

    t = (b.merge(geo[["site_nr", "iso_year", "nn_dist_km", "nbr_kernel",
                      "n_nbr_10km"]], on=["site_nr", "iso_year"],
                 how="left", validate="one_to_one")
          .merge(yr, on=["site_nr", "iso_year"], how="left", validate="one_to_one")
          .merge(clim[["site_nr", "curr3_mean_clim", "curr15_mean_clim",
                       "curr3_p90_clim", "temp3_mean_clim",
                       "sal3_share_sampled_days_lt30_clim"]],
                 on="site_nr", how="left", validate="many_to_one")
          .merge(dep[["site_nr", "depth_median", "n_reports"]],
                 on="site_nr", how="left", validate="many_to_one")
          .merge(ny[["site_nr"] + NYTEK].drop_duplicates("site_nr"),
                 on="site_nr", how="left", validate="many_to_one"))
    t["log_nn_dist_km"] = np.log(t["nn_dist_km"])
    t["log_depth_median"] = np.log(t["depth_median"])
    t["has_depth"] = t["depth_median"].notna()
    t["has_nytek"] = t[NYTEK].notna().all(axis=1)
    return t


def coverage(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for outcome, elig in (("treatment weeks", "eligible_burden_rate"),
                          ("adult-female lice", "eligible_lice_level")):
        base = t[t[elig].astype(bool)]
        for level, cols in (("core national", CORE),
                            ("physical-site augmented", CORE + DEPTH),
                            ("NYTEK enriched", CORE + DEPTH + NYTEK)):
            cc = base.dropna(subset=cols + ["production_area_id"])
            rows.append(dict(outcome=outcome, level=level,
                             locality_years=len(cc),
                             localities=cc["site_nr"].nunique(),
                             pct_of_eligible_ly=round(100 * len(cc) / len(base), 1)))
    return pd.DataFrame(rows)


def vif(df: pd.DataFrame, cols: list[str], with_po: bool) -> pd.Series:
    X = df[cols].copy()
    X = (X - X.mean()) / X.std()
    if with_po:
        X = X.join(pd.get_dummies(df["production_area_id"].astype(int),
                                  prefix="po", drop_first=True).astype(float))
    X = X.assign(const=1.0)
    out = {}
    for c in cols:
        y = X[c].to_numpy()
        Z = X.drop(columns=c).to_numpy()
        beta, *_ = np.linalg.lstsq(Z, y, rcond=None)
        r2 = 1 - ((y - Z @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        out[c] = 1 / (1 - r2) if r2 < 1 else np.inf
    return pd.Series(out)


def smd(a: pd.Series, b: pd.Series) -> float:
    a, b = a.dropna(), b.dropna()
    s = np.sqrt((a.var() + b.var()) / 2)
    return (a.mean() - b.mean()) / s if s > 0 else np.nan


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    t = assemble()
    t.to_csv(PROC / "rq1_predictor_table.csv", index=False, encoding="utf-8-sig")
    print(f"assembled {len(t)} in-population locality-years\n")

    cov = coverage(t)
    cov.to_csv(TAB / "rq1_coverage_by_level.csv", index=False)
    print("=== complete-case coverage by model level ===")
    print(cov.to_string(index=False))

    # collinearity at the analytical sample
    a = t[t["eligible_burden_rate"].astype(bool)].dropna(
        subset=CORE + DEPTH + ["production_area_id"])
    env = CORE + DEPTH + ["temp3_mean_clim", "curr15_mean_clim",
                          "curr3_p90_clim", "sal3_share_sampled_days_lt30_clim",
                          "n_nbr_10km"]
    corr = a[env].corr(method="spearman")
    corr.round(3).to_csv(TAB / "rq1_predictor_correlations.csv")
    print("\n=== Spearman among candidate environmental predictors ===")
    pairs = []
    for i, x in enumerate(env):
        for y in env[i + 1:]:
            pairs.append((abs(corr.loc[x, y]), x, y, corr.loc[x, y]))
    for r, x, y, raw in sorted(pairs, reverse=True)[:10]:
        flag = "  <- same quantity, one only" if r > 0.8 else ""
        print(f"  {raw:+.3f}  {x} ~ {y}{flag}")

    v_core = pd.DataFrame({
        "vif_no_po": vif(a, CORE + DEPTH, False),
        "vif_with_po": vif(a, CORE + DEPTH, True),
    })
    v_core.round(2).to_csv(TAB / "rq1_predictor_vif.csv")
    print("\n=== VIF, core + depth block (with and without production-area FE) ===")
    print(v_core.round(2).to_string())

    # R2 of each predictor on production area alone -- how much PO FE absorbs
    print("\n=== share of each predictor's variance absorbed by PO fixed effects ===")
    po = pd.get_dummies(a["production_area_id"].astype(int), drop_first=True).astype(float)
    po["const"] = 1.0
    for c in CORE + DEPTH:
        y = ((a[c] - a[c].mean()) / a[c].std()).to_numpy()
        beta, *_ = np.linalg.lstsq(po.to_numpy(), y, rcond=None)
        r2 = 1 - ((y - po.to_numpy() @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        print(f"  {c:<28} R2 on PO = {r2:.3f}")

    # standardized mean differences, locality level
    loc = (t[t["eligible_burden_rate"].astype(bool)]
           .assign(trt_rate=lambda d: d["n_trtrec_weeks_fish"] / d["n_weeks_fish_reported"])
           .groupby("site_nr").agg(
               trt_rate=("trt_rate", "mean"),
               lice=("lice_af_mean_counted", "mean"),
               temp3=("temp3_mean_clim", "first"),
               sal3=("sal3_mean_w1_40", "mean"),
               curr3=("curr3_mean_clim", "first"),
               nn_dist=("log_nn_dist_km", "mean"),
               kernel=("nbr_kernel", "mean"),
               po=("production_area_id", "first"),
               special=("is_special_purpose", "first"),
               has_depth=("has_depth", "first"),
               has_nytek=("has_nytek", "first")))
    loc["special"] = loc["special"].fillna(False).astype(float)
    rows = []
    for sub in ("has_depth", "has_nytek"):
        inc, exc = loc[loc[sub]], loc[~loc[sub]]
        for v in ("trt_rate", "lice", "temp3", "sal3", "curr3", "nn_dist",
                  "kernel", "po", "special"):
            d = smd(inc[v], exc[v])
            rows.append(dict(subsample=sub, variable=v, n_included=len(inc),
                             n_excluded=len(exc), smd=round(d, 3),
                             material=abs(d) > SMD_FLAG))
    s = pd.DataFrame(rows)
    s.to_csv(TAB / "rq1_subsample_smd.csv", index=False)
    print(f"\n=== standardized mean differences, included minus excluded "
          f"(|SMD| > {SMD_FLAG} flagged) ===")
    for sub, g in s.groupby("subsample", sort=False):
        print(f"  {sub}: {g['n_included'].iloc[0]} included vs "
              f"{g['n_excluded'].iloc[0]} excluded localities")
        for _, r in g.iterrows():
            print(f"    {r['variable']:<10} {r['smd']:+.3f}"
                  + ("   <- material" if r["material"] else ""))

    print(f"\nWrote tables to {TAB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
