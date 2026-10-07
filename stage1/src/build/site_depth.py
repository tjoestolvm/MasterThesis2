"""
Locality physical depth from measured environmental-survey stations.

Input is `data/processed/env_station_depths.csv`: one row per station
measurement, from Fiskeridirektoratet's `envreportreg-public` B surveys.
Each station is a georeferenced grab point around the cages with a measured
`depthMeters`.

**This module does not pick a statistic silently.** It reports the
within-report and within-locality distributions, compares median against mean
and robust quantiles, and writes all of them. The default candidate carried
forward is the **locality median of per-report medians** -- robust to both a
single deep station and a single unusual survey -- and explicitly *not* the
maximum, which is a station-placement artefact as much as a site property.

Two design points that follow from how the surveys are run:

1. **Aggregate in two stages, report first then locality.** Stations within a
   report share a survey design and a vessel; reports within a locality do not.
   Collapsing all stations at once would weight a 17-station survey nearly
   twice as heavily as an 8-station one.

2. **Survey timing is regulated** (`cause` is typically maximumLoad or
   beforeExposing), so *which* localities have a report, and *when*, is
   selected on production state. Depth itself is physical and not plausibly
   affected, but the report date and station count are carried so sensitivity
   to survey vintage can be tested rather than assumed away.

`hard_bottom_share` is computed but deliberately marked secondary: it may
measure where the surveyor chose to put grabs rather than what the seabed is
made of. The module audits that directly -- against station count, survey
vintage and cause -- and the result decides whether it is usable.

Writes:
    data/processed/site_depth.csv        one row per locality
    data/processed/site_depth_report.csv one row per report (audit trail)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
STATIONS = PROC / "env_station_depths.csv"
FRAME = PROC / "population_frame.csv"
NYTEK = PROC / "nytek_sites.csv"
PL_MANIFEST = PROC / "preventlice_manifest.csv"
OUT = PROC / "site_depth.csv"
OUT_REPORT = PROC / "site_depth_report.csv"

MIN_STATIONS = 3          # a report with 1-2 grabs is not a depth survey
DEPTH_MIN, DEPTH_MAX = 1.0, 1200.0


def main() -> None:
    st = pd.read_csv(STATIONS, encoding="utf-8-sig")
    st["measurement_date"] = pd.to_datetime(st["measurement_date"], errors="coerce")
    st["depth_m"] = pd.to_numeric(st["depth_m"], errors="coerce")

    n0 = len(st)
    # Flag rather than silently drop: one report in the audit sample reported
    # 0.0 m, which is a QA case, not a shallow site.
    st["qa_depth_implausible"] = ~st["depth_m"].between(DEPTH_MIN, DEPTH_MAX)
    n_bad = int(st["qa_depth_implausible"].sum())
    ok = st[~st["qa_depth_implausible"] & st["depth_m"].notna()].copy()
    print(f"stations: {n0:,} rows, {n_bad} outside [{DEPTH_MIN}, {DEPTH_MAX}] m "
          f"flagged, {len(ok):,} usable\n")

    # ---------- stage 1: per report ---------------------------------------
    g = ok.groupby(["site_nr", "report_id"])
    rep = pd.DataFrame({
        "n_stations": g["depth_m"].size(),
        "depth_median": g["depth_m"].median(),
        "depth_mean": g["depth_m"].mean(),
        "depth_p25": g["depth_m"].quantile(.25),
        "depth_p75": g["depth_m"].quantile(.75),
        "depth_min": g["depth_m"].min(),
        "depth_max": g["depth_m"].max(),
        "date": g["measurement_date"].first(),
        "cause": g["cause"].first(),
    }).reset_index()
    rep["iso_year"] = rep["date"].dt.year.astype("Int16")
    rep["in_window"] = rep["iso_year"].between(FROM_YEAR, TO_YEAR)
    rep["spread_iqr"] = rep["depth_p75"] - rep["depth_p25"]
    rep = rep[rep["n_stations"] >= MIN_STATIONS]
    rep.to_csv(OUT_REPORT, index=False, encoding="utf-8-sig")

    print("=== within-report station spread (how flat is a survey grid?) ===")
    print(f"  stations per report : median {rep['n_stations'].median():.0f}, "
          f"p10 {rep['n_stations'].quantile(.1):.0f}, "
          f"p90 {rep['n_stations'].quantile(.9):.0f}, max {rep['n_stations'].max():.0f}")
    print(f"  IQR within a report : median {rep['spread_iqr'].median():.1f} m, "
          f"p90 {rep['spread_iqr'].quantile(.9):.1f} m")
    print(f"  max minus min       : median {(rep['depth_max']-rep['depth_min']).median():.1f} m, "
          f"p90 {(rep['depth_max']-rep['depth_min']).quantile(.9):.1f} m")
    print(f"  median vs mean      : median |diff| "
          f"{(rep['depth_median']-rep['depth_mean']).abs().median():.2f} m, "
          f"p90 {(rep['depth_median']-rep['depth_mean']).abs().quantile(.9):.2f} m")

    # ---------- stage 2: per locality -------------------------------------
    def agg(d: pd.DataFrame, suffix: str) -> pd.DataFrame:
        gg = d.groupby("site_nr")
        return pd.DataFrame({
            f"depth_median{suffix}": gg["depth_median"].median(),
            f"depth_mean{suffix}": gg["depth_mean"].mean(),
            f"depth_p25{suffix}": gg["depth_p25"].median(),
            f"depth_p75{suffix}": gg["depth_p75"].median(),
            f"depth_max{suffix}": gg["depth_max"].max(),
            f"n_reports{suffix}": gg["report_id"].nunique(),
            f"n_stations_total{suffix}": gg["n_stations"].sum(),
            f"first_survey{suffix}": gg["date"].min(),
            f"last_survey{suffix}": gg["date"].max(),
        })

    all_rep = agg(rep, "")
    win_rep = agg(rep[rep["in_window"].fillna(False)], "_win")
    site = all_rep.join(win_rep, how="outer").reset_index()

    # within-locality stability across surveys
    stab = (rep.groupby("site_nr")["depth_median"]
               .agg(["std", lambda s: s.max() - s.min()]))
    stab.columns = ["depth_between_report_sd", "depth_between_report_range"]
    site = site.merge(stab.reset_index(), on="site_nr", how="left")

    print("\n=== within-locality stability across surveys ===")
    multi = site[site["n_reports"] > 1]
    print(f"  localities with >1 report: {len(multi)} of {len(site)}")
    print(f"  SD of report medians     : median {multi['depth_between_report_sd'].median():.2f} m, "
          f"p90 {multi['depth_between_report_sd'].quantile(.9):.2f} m")
    print(f"  range of report medians  : median {multi['depth_between_report_range'].median():.2f} m, "
          f"p90 {multi['depth_between_report_range'].quantile(.9):.2f} m")

    print("\n=== candidate locality statistics compared ===")
    c = site.dropna(subset=["depth_median", "depth_mean", "depth_max"])
    for a, b in (("depth_median", "depth_mean"), ("depth_median", "depth_max")):
        d = c[b] - c[a]
        print(f"  {b:<12} minus {a:<13}: median {d.median():+.1f} m, "
              f"p90 {d.quantile(.9):+.1f} m, spearman {c[a].corr(c[b], method='spearman'):.3f}")
    print(f"  all-reports vs in-window median: spearman "
          f"{site['depth_median'].corr(site['depth_median_win'], method='spearman'):.3f}, "
          f"median |diff| {(site['depth_median']-site['depth_median_win']).abs().median():.2f} m")

    # ---------- hard bottom share, audited --------------------------------
    hb = ok.dropna(subset=["bottom_type"]).copy()
    hb["is_hard"] = hb["bottom_type"].astype(str).str.lower().str.contains("hard")
    hbs = hb.groupby("site_nr").agg(
        hard_bottom_share=("is_hard", "mean"),
        n_stations_bottom=("is_hard", "size")).reset_index()
    site = site.merge(hbs, on="site_nr", how="left")

    print("\n=== hard_bottom_share: artefact audit ===")
    h = site.dropna(subset=["hard_bottom_share"])
    print(f"  localities with bottom_type: {len(h)}")
    print(f"  share distribution: median {h['hard_bottom_share'].median():.3f}, "
          f"p90 {h['hard_bottom_share'].quantile(.9):.3f}, "
          f"exact 0 {100*(h['hard_bottom_share']==0).mean():.1f}%, "
          f"exact 1 {100*(h['hard_bottom_share']==1).mean():.1f}%")
    for v, lbl in (("n_stations_bottom", "n stations"),
                   ("n_reports", "n reports"),
                   ("depth_median", "depth")):
        r = h["hard_bottom_share"].corr(h[v], method="spearman")
        print(f"  spearman vs {lbl:<11}: {r:+.3f}"
              + ("   <- design-driven, treat with caution" if abs(r) > 0.2 else ""))

    # ---------- validation against the two rejected candidates ------------
    print("\n=== validation against other depth candidates ===")
    if NYTEK.exists():
        ny = pd.read_csv(NYTEK, encoding="utf-8-sig")
        col = next((c for c in ny.columns if "anchor" in c.lower()), None)
        if col:
            j = site.merge(ny[["site_nr", col]].dropna(), on="site_nr").dropna(
                subset=["depth_median"])
            print(f"  NYTEK {col} (n={len(j)}): measured median "
                  f"{j['depth_median'].median():.1f} m vs anchor "
                  f"{j[col].median():.1f} m | spearman "
                  f"{j['depth_median'].corr(j[col], method='spearman'):.3f}, "
                  f"pearson {j['depth_median'].corr(j[col]):.3f}")
    if PL_MANIFEST.exists():
        pl = pd.read_csv(PL_MANIFEST, encoding="utf-8-sig")[["site_nr", "depth_max"]]
        pl = pl.rename(columns={"depth_max": "pl_profile_max"})
        j = site.merge(pl, on="site_nr").dropna(subset=["depth_median"])
        cap = j[j["pl_profile_max"] >= 100]
        print(f"  PreventLice profile max (n={len(j)}): measured median "
              f"{j['depth_median'].median():.1f} m vs profile "
              f"{j['pl_profile_max'].median():.1f} m | spearman "
              f"{j['depth_median'].corr(j['pl_profile_max'], method='spearman'):.3f}")
        if len(cap):
            print(f"    of the {len(cap)} at the 100 m cap, true measured depth "
                  f"ranges {cap['depth_median'].min():.0f}-{cap['depth_median'].max():.0f} m "
                  f"(median {cap['depth_median'].median():.0f}) -- the cap hides real variation")

    # ---------- coverage ---------------------------------------------------
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    pop = set(frame.loc[frame["in_rq1_population"], "site_nr"].astype(int))
    site.to_csv(OUT, index=False, encoding="utf-8-sig")

    have = set(site.dropna(subset=["depth_median"])["site_nr"].astype(int))
    have_w = set(site.dropna(subset=["depth_median_win"])["site_nr"].astype(int))
    print(f"\n=== coverage of the {len(pop)}-locality RQ1 population ===")
    print(f"  any measured depth      : {len(pop & have)} ({100*len(pop & have)/len(pop):.1f}%)")
    print(f"  in-window depth         : {len(pop & have_w)} ({100*len(pop & have_w)/len(pop):.1f}%)")
    print(f"\nWrote {OUT.relative_to(ROOT)} ({len(site)} localities)")
    print(f"Wrote {OUT_REPORT.relative_to(ROOT)} ({len(rep)} reports)")


if __name__ == "__main__":
    main()
