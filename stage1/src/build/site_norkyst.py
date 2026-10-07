"""
Site environmental summaries from the NorKyst-800 extraction.

Input: data/interim/norkyst/*.parquet -- one file per sampled date, one row per
site x hour x depth, written by src/fetch/norkyst_sites.py (one Wednesday per
ISO week, eight readings a day every 3 h, at 3 m and 15 m).

Two constructions, both approved 2026-09-17:

1. **Common-window year-specific summaries** -- ISO weeks 1-40 of every year
   2021-2025. Labelled `*_w1_40`, never "annual": they cover identical calendar
   ground in every year, which is the point, and they are not a full year. The
   archive ends 2025-10-05, the last day of ISO week 40, so 2025 is complete on
   this window and nothing is imputed.

2. **Multi-year climatology** -- all 52 weeks of the complete years 2021-2024.
   The stable site characteristic. 2025 is excluded because it is not a
   complete year, not because it is different.

Operating current enters RQ1 primarily as the climatology (a physical site
property). The year-specific current summary is built too, so its interannual
stability can be measured; the module reports that measurement and it decides
whether year-specific current is worth a robustness run.

Construction choices:

- **Speed is mean(|v|)**, computed from instantaneous hourly u, v upstream.
- **Systematic weekly temporal sampling, not weekly means.** The extraction takes
  ONE day per ISO week (the Wednesday) with eight 3-hourly readings. Each sampled
  day is reduced to its daily mean first, so no week counts more than once. These
  are therefore summaries over a systematic sample of one day per week -- they are
  NOT means over continuous weekly coverage, and no variable name or description
  may imply that they are.
- **Stratification is S15 - S3**, positive when the surface is fresher. The
  biological review identified stratification, not mean salinity, as the
  mechanism: a thin brackish lens over saline water keeps copepodids off fish.
- **Low-salinity exposure is a share of sampled days** (one per ISO week) with
  daily-mean S(3 m) below a threshold -- not a share of all days or of full weeks. Two thresholds are written -- 25 and 30 -- because the literature
  places the effective barrier between them; neither is picked here.

Writes:
    data/processed/site_norkyst_year.csv  site x iso_year, weeks 1-40
    data/processed/site_norkyst_clim.csv  site, 2021-2024 all weeks
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IN_DIR = ROOT / "data" / "interim" / "norkyst"
PROC = ROOT / "data" / "processed"
FRAME = PROC / "population_frame.csv"
OUT_YEAR = PROC / "site_norkyst_year.csv"
OUT_CLIM = PROC / "site_norkyst_clim.csv"

WINDOW_WEEKS = (1, 40)
CLIM_YEARS = (2021, 2022, 2023, 2024)
SAL_THRESHOLDS = (25.0, 30.0)
SUMMER_WEEKS = (27, 39)          # peak-temperature and lice season
WINTER_WEEKS = (1, 13)


def load() -> pd.DataFrame:
    cols = ["site_nr", "iso_year", "iso_week", "depth_m", "speed_ms",
            "temp_c", "sal_psu"]
    files = sorted(IN_DIR.glob("2*.parquet"))
    if not files:
        raise FileNotFoundError("no NorKyst date files -- run src.fetch.norkyst_sites")
    return pd.concat((pd.read_parquet(f, columns=cols) for f in files),
                     ignore_index=True)


def sampled_day_means(d: pd.DataFrame) -> pd.DataFrame:
    """One row per site x sampled day (one per ISO week), depths as columns.

    The mean over that day's eight 3-hourly readings -- a daily mean on the one
    sampled day, not a weekly mean.
    """
    w = (d.groupby(["site_nr", "iso_year", "iso_week", "depth_m"])
          [["speed_ms", "temp_c", "sal_psu"]].mean().unstack("depth_m"))
    w.columns = [f"{v}_{int(z)}m" for v, z in w.columns]
    w = w.reset_index()
    # speed percentiles need the hourly readings, not the daily means
    return w


def summarise(w: pd.DataFrame, hourly: pd.DataFrame, keys: list[str],
              suffix: str) -> pd.DataFrame:
    g = w.groupby(keys)
    out = pd.DataFrame({
        f"temp3_mean{suffix}": g["temp_c_3m"].mean(),
        f"temp15_mean{suffix}": g["temp_c_15m"].mean(),
        f"sal3_mean{suffix}": g["sal_psu_3m"].mean(),
        f"sal15_mean{suffix}": g["sal_psu_15m"].mean(),
        f"strat_s15_minus_s3{suffix}": (g["sal_psu_15m"].mean()
                                        - g["sal_psu_3m"].mean()),
        f"n_sampled_days{suffix}": g["temp_c_3m"].size(),
    })
    for thr in SAL_THRESHOLDS:
        out[f"sal3_share_sampled_days_lt{int(thr)}{suffix}"] = g["sal_psu_3m"].apply(
            lambda s, t=thr: (s < t).mean())
    # current: from hourly |v| samples so percentiles are real percentiles
    hg = hourly.groupby(keys + ["depth_m"])["speed_ms"]
    stats = hg.agg(["mean", "median", lambda s: s.quantile(0.9)])
    stats.columns = ["mean", "median", "p90"]
    stats = stats.unstack("depth_m")
    stats.columns = [f"curr{int(z)}_{stat}{suffix}" for stat, z in stats.columns]
    return out.join(stats).reset_index()


def main() -> None:
    d = load()
    print(f"loaded {len(d):,} readings, {d['site_nr'].nunique()} sites, "
          f"{d.groupby(['iso_year','iso_week']).ngroups} site-weeks sampled\n")

    w = sampled_day_means(d)

    # ---------- 1. common window, year-specific ---------------------------
    lo, hi = WINDOW_WEEKS
    win_w = w[w["iso_week"].between(lo, hi)]
    win_h = d[d["iso_week"].between(lo, hi)]
    yr = summarise(win_w, win_h, ["site_nr", "iso_year"], "_w1_40")
    yr.to_csv(OUT_YEAR, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT_YEAR.relative_to(ROOT)} ({len(yr)} site-years)")
    print("  sampled days per site-year:",
          yr["n_sampled_days_w1_40"].value_counts().sort_index().to_dict())

    # ---------- 2. climatology, complete years ----------------------------
    cw = w[w["iso_year"].isin(CLIM_YEARS)]
    ch = d[d["iso_year"].isin(CLIM_YEARS)]
    clim = summarise(cw, ch, ["site_nr"], "_clim")
    s_lo, s_hi = SUMMER_WEEKS
    v_lo, v_hi = WINTER_WEEKS
    clim = clim.merge(
        cw[cw["iso_week"].between(s_lo, s_hi)].groupby("site_nr")["temp_c_3m"]
          .mean().rename("temp3_summer_clim"), on="site_nr", how="left")
    clim = clim.merge(
        cw[cw["iso_week"].between(v_lo, v_hi)].groupby("site_nr")["temp_c_3m"]
          .mean().rename("temp3_winter_clim"), on="site_nr", how="left")
    clim.to_csv(OUT_CLIM, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT_CLIM.relative_to(ROOT)} ({len(clim)} sites)\n")

    # ---------- distributions ----------------------------------------------
    show = ["temp3_mean_clim", "temp3_summer_clim", "temp3_winter_clim",
            "sal3_mean_clim", "strat_s15_minus_s3_clim",
            "sal3_share_sampled_days_lt25_clim", "sal3_share_sampled_days_lt30_clim",
            "curr3_mean_clim", "curr3_p90_clim", "curr15_mean_clim"]
    print("=== climatology distributions across sites ===")
    print(clim[show].describe(percentiles=[.1, .5, .9]).T
          [["count", "mean", "std", "min", "10%", "50%", "90%", "max"]]
          .round(3).to_string())

    # ---------- interannual stability --------------------------------------
    print("\n=== interannual stability, weeks 1-40 (decides current's role) ===")
    print(f"{'variable':<24}{'between-site share':>20}{'adj.-year spearman':>22}")
    for v in ("curr3_mean_w1_40", "curr15_mean_w1_40", "temp3_mean_w1_40",
              "sal3_mean_w1_40", "strat_s15_minus_s3_w1_40",
              "sal3_share_sampled_days_lt30_w1_40"):
        x = yr[["site_nr", "iso_year", v]].dropna()
        site_means = x.groupby("site_nr")[v].transform("mean")
        between = site_means.var()
        within = (x[v] - site_means).var()
        share = between / (between + within)
        p = x.pivot(index="site_nr", columns="iso_year", values=v)
        rhos = [p[a].corr(p[b], method="spearman")
                for a, b in zip(p.columns[:-1], p.columns[1:])]
        print(f"{v:<24}{share:>20.3f}{np.nanmean(rhos):>22.3f}")

    # ---------- coverage ----------------------------------------------------
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    pop = set(frame.loc[frame["in_rq1_population"], "site_nr"].astype(int))
    have = set(clim.dropna(subset=["temp3_mean_clim"])["site_nr"].astype(int))
    print(f"\ncoverage: {len(pop & have)} of {len(pop)} RQ1 localities "
          f"({100 * len(pop & have) / len(pop):.1f}%)")
    missing = sorted(pop - have)
    if missing:
        print(f"  unresolved on the grid: {missing}")


if __name__ == "__main__":
    main()
