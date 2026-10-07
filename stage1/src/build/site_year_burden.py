"""
Site-year burden outcomes, aggregated from the canonical site-week panel.

One row per locality x ISO year, for every in-population locality-year plus the
out-of-population locality-years the panel retains for QA. **No minimum-exposure
filter is applied here.** The table carries every locality-year with its exposure
columns and two eligibility flags; the analytical sample is chosen downstream and
reported as a sensitivity curve, so the threshold is a visible analysis choice
rather than a silent property of the data.

Outcome hierarchy (approved 2026-09-17), two primary families:

    1  n_trtrec_weeks_fish      total recorded treatment-week burden,
                                modelled as a count with log(n_weeks_fish_reported)
                                offset -- never as a hand-computed rate regressand
    2  lice_af_mean_counted     adult-female lice level over counted weeks

Everything else is pre-specified secondary: the medicinal / non-medicinal split,
the handling / in-feed split, the 2024-25 subtypes, the distributional lice
measures, threshold exceedance, and the mobile / total-motile stages.

**Sessile stages are a diagnostic, not an outcome.** The external-infection-pressure
reading was put to biological review and rejected: the count is temperature-integrated
rather than a settlement measure, treatments do reduce attached stages, and only 9-19%
of those present are counted with a farm-specific efficiency confounded with the site
effects RQ1 estimates. See `site_year_schema.py`.

A medicinal treatment count is **not** a "composition" outcome. If treatment-method
composition is analysed it must be defined explicitly conditional on treating --
i.e. on the subset with `n_trtrec_weeks_fish > 0` -- and labelled as such.

Two constructions that differ from the first draft of the design:

**Spring threshold.** The 0.2 adult-female limit is region-differentiated, not
national weeks 16-26: lakselusforskriften sets weeks 16-21 from Nord-Trondelag
southwards and weeks 21-26 for Nordland, Troms and Finnmark. Verified in the data
(PO1-6 weeks 16-21, PO8-13 weeks 21-26, PO7 carries both because the rule is
county-based and Bindal sits in PO7). Rather than hard-code a regional table, the
locality's own window is read directly off `lice_limit_week == 0.2`, which is
correct by construction and survives a change in the regulation.

The source flag uses `>=`, and that is legally right, not a data quirk: the
regulation is worded "faerre enn 0,2", so the limit is breached at exactly 0.2.

**Treatment blocks.** Runs are computed over `treatment_recorded_week & fish
reported`, the same risk set as the treatment count, so blocks can never exceed
treatment weeks. Computing the run over the unrestricted flag produced
`n_blocks > n_trt` in 9 locality-years. Blocks remain a **contiguity diagnostic**,
not an RQ1 outcome: split-half reliability of weeks-per-block is 0.31, and half its
cross-sectional rank variation is implied by the count and exposure alone.

Writes:
    data/processed/site_year_burden.csv
    data/processed/qa_site_year_burden.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.build import site_year_schema as Y
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "data" / "interim" / "site_week_panel.parquet"
FRAME = ROOT / "data" / "processed" / "population_frame.csv"
OUT = ROOT / "data" / "processed" / "site_year_burden.csv"
OUT_QA = ROOT / "data" / "processed" / "qa_site_year_burden.csv"

SPRING_LIMIT = 0.2


def _b(s: pd.Series) -> pd.Series:
    """Nullable boolean -> plain bool, NA as False. Safe only where NA means 'no'."""
    return s.fillna(False).astype(bool)


def _count_blocks(is_trt: np.ndarray) -> int:
    """Maximal runs of consecutive True in a week-ordered array."""
    if not is_trt.any():
        return 0
    return int(np.sum(is_trt & ~np.concatenate(([False], is_trt[:-1]))))


def seasonal_expectation(panel: pd.DataFrame) -> pd.Series:
    """Expected treatment weeks per locality-year from the national week profile.

    Indirect standardisation is NOT used as an outcome. The rejected SMR imposes a
    coefficient of 1.0 on this composition index, and freeing it gives roughly 0.15
    -- the constraint is rejected by the data, and the SMR raised the ICC by 0.001.
    The expectation is carried so the index can enter the model as a covariate with
    a freely estimated coefficient instead.
    """
    fish = panel[panel["fish_status"].eq("reported_fish_present")]
    nat = (fish.groupby(["iso_year", "iso_week"])["treatment_recorded_week"]
               .apply(lambda s: _b(s).mean()).rename("nat_rate"))
    j = fish.join(nat, on=["iso_year", "iso_week"])
    return j.groupby(["site_nr", "iso_year"])["nat_rate"].sum()


def build(panel: pd.DataFrame) -> pd.DataFrame:
    p = panel.sort_values(["site_nr", "iso_year", "iso_week"]).copy()

    F = p["fish_status"].eq("reported_fish_present")
    C = p["lice_counted"].eq("yes")
    T = _b(p["treatment_recorded_week"])
    TF = T & F                      # treatment weeks inside the fish risk set
    spring = p["lice_limit_week"].astype("Float64").eq(SPRING_LIMIT).fillna(False)
    af = p["adult_female_lice"].astype("Float64")

    p = p.assign(_F=F, _C=C, _TF=TF, _spring=spring)
    for name, col in (("_med", "treatment_medicinal_week"),
                      ("_nonmed", "treatment_nonmedicinal_week"),
                      ("_bath", "treatment_bath_week"),
                      ("_feed", "treatment_feed_week")):
        p[name] = _b(p[col]) & F
    # Handling means crowding and pumping: bath, mechanical, thermal, freshwater.
    # In-feed involves no handling at all. This is the welfare- and cost-relevant
    # cut, and unlike the 2024-25 subtypes it is available for all five years.
    p["_handling"] = (p["_bath"] | p["_nonmed"])
    p["_infeed"] = p["_feed"]

    g = p.groupby(["site_nr", "iso_year"], sort=True)

    out = pd.DataFrame({
        "weeks_in_iso_year": g["weeks_in_iso_year"].first(),
        "n_weeks_registered": g.size(),
        "n_weeks_bw_row": g["bw_row_present"].apply(lambda s: int(_b(s).sum())),
        "n_weeks_fish_reported": g["_F"].sum(),
        "n_weeks_lice_counted": g["_C"].sum(),
        "n_trtrec_weeks_fish": g["_TF"].sum(),
        "n_trtrec_weeks_medicinal": g["_med"].sum(),
        "n_trtrec_weeks_nonmedicinal": g["_nonmed"].sum(),
        "n_trtrec_weeks_handling": g["_handling"].sum(),
        "n_trtrec_weeks_infeed": g["_infeed"].sum(),
        "n_trtrec_blocks": g["_TF"].apply(lambda s: _count_blocks(s.to_numpy(dtype=bool))),
        "n_weeks_handling_only": g.apply(
            lambda d: int((d["treatment_week_class"].eq("handling_only") & d["_F"]).sum()),
            include_groups=False),
        "n_weeks_infeed_only": g.apply(
            lambda d: int((d["treatment_week_class"].eq("infeed_only") & d["_F"]).sum()),
            include_groups=False),
        "n_trtrec_weeks_whole_site": g.apply(
            lambda d: int((_b(d["treatment_whole_site"]) & d["_TF"]).sum()),
            include_groups=False),
        "n_weeks_handling_and_infeed": g.apply(
            lambda d: int((d["treatment_week_class"].eq("handling_and_infeed") & d["_F"]).sum()),
            include_groups=False),
        "n_counted_weeks_over_limit": g.apply(
            lambda d: int((_b(d["over_limit_reported"]) & d["_C"]).sum()),
            include_groups=False),
        "n_springwindow_weeks_counted": g.apply(
            lambda d: int((d["_spring"] & d["_C"]).sum()), include_groups=False),
        "n_springwindow_weeks_af_ge_020": g.apply(
            lambda d: int((d["_spring"] & d["_C"]
                           & d["adult_female_lice"].astype("Float64")
                              .ge(SPRING_LIMIT).fillna(False)).sum()),
            include_groups=False),
        # lice levels over counted weeks -- H7 guarantees af is null iff not
        # counted, but the mask is written explicitly so the code states its own
        # denominator rather than inheriting it from an invariant.
        "lice_af_mean_counted": g.apply(
            lambda d: d.loc[d["_C"], "adult_female_lice"].astype("Float64").mean(),
            include_groups=False),
        "lice_af_median_counted": g.apply(
            lambda d: d.loc[d["_C"], "adult_female_lice"].astype("Float64").median(),
            include_groups=False),
        "lice_af_p75_counted": g.apply(
            lambda d: d.loc[d["_C"], "adult_female_lice"].astype("Float64")
                       .quantile(0.75, interpolation=Y.QUANTILE_INTERPOLATION),
            include_groups=False),
        "lice_af_p90_counted": g.apply(
            lambda d: d.loc[d["_C"], "adult_female_lice"].astype("Float64")
                       .quantile(0.90, interpolation=Y.QUANTILE_INTERPOLATION),
            include_groups=False),
        "lice_af_max_counted": g.apply(
            lambda d: d.loc[d["_C"], "adult_female_lice"].astype("Float64").max(),
            include_groups=False),
        "lice_mobile_mean_counted": g.apply(
            lambda d: d.loc[d["_C"], "mobile_lice"].astype("Float64").mean(),
            include_groups=False),
        "lice_total_motile_mean_counted": g.apply(
            lambda d: (d.loc[d["_C"], "mobile_lice"].astype("Float64")
                       + d.loc[d["_C"], "adult_female_lice"].astype("Float64")).mean(),
            include_groups=False),
        "lice_sessile_mean_counted": g.apply(
            lambda d: d.loc[d["_C"], "sessile_lice"].astype("Float64").mean(),
            include_groups=False),
        # Counting-effort diagnostic, not biology. A site that repeatedly reports
        # zero attached stages while carrying adult females is probably not
        # looking hard; used as a robustness split on that site's AF reliability.
        "share_counted_weeks_sessile_zero_given_af_pos": g.apply(
            lambda d: (d.loc[d["_C"] & d["adult_female_lice"].astype("Float64").gt(0),
                             "sessile_lice"].astype("Float64").eq(0).mean()
                       if int((d["_C"] & d["adult_female_lice"].astype("Float64")
                                          .gt(0).fillna(False)).sum()) else pd.NA),
            include_groups=False),
        "mean_week_in_spell": g.apply(
            lambda d: d.loc[d["_F"], "week_in_spell"].astype("Float64").mean(),
            include_groups=False),
        "share_fish_weeks_spell_1_12": g.apply(
            lambda d: (d.loc[d["_F"], "week_in_spell"].astype("Float64").le(12).mean()
                       if int(d["_F"].sum()) else np.nan),
            include_groups=False),
        "n_spells_touching_year": g["fish_spell_id"].nunique(),
        "n_treatment_rows_raw": g["n_treatment_rows_raw"].sum(min_count=1),
        "n_treatment_rows_dedup": g["n_treatment_rows_dedup"].sum(min_count=1),
        "n_qa_fish_count_conflict": g["qa_fish_count_conflict"].apply(
            lambda s: int(_b(s).sum())),
        "n_qa_orphan_row": g["qa_orphan_row"].apply(lambda s: int(_b(s).sum())),
        "n_qa_treatment_without_fish": g["qa_treatment_without_fish"].apply(
            lambda s: int(_b(s).sum())),
        "n_temp_implausible": g["sea_temp_flag"].apply(
            lambda s: int(s.isin(["implausible_high", "implausible_low"]).sum())),
        # inherited frame attributes -- never recomputed here
        "in_rq1_population": g["in_rq1_population"].first(),
        "registry_status": g["registry_status"].first(),
        "has_nytek_certificate": g["has_nytek_certificate"].first(),
        "is_special_purpose": g["is_special_purpose"].first(),
        "special_purpose_tokens": g["special_purpose_tokens"].first(),
        "placement_type": g["placement_type"].first(),
        "production_area_id": g["production_area_id"].apply(
            lambda s: s.dropna().iloc[0] if s.notna().any() else pd.NA),
    }).reset_index()

    # --- subtyped outcomes: 2024-2025 only ---------------------------------
    # `.sum()` on an all-NA nullable group returns 0 and `.any()` returns False.
    # Both fabricate a zero. Guard explicitly, then assert (Y7).
    pre = out["iso_year"] < Y.SUBTYPE_FIRST_YEAR
    for name, col in (("n_trtrec_weeks_mechanical", "treatment_mechanical_week"),
                      ("n_trtrec_weeks_thermal", "treatment_thermal_week"),
                      ("n_trtrec_weeks_freshwater", "treatment_freshwater_week"),
                      ("n_trtrec_weeks_other_nonmed", "treatment_other_nonmed_week")):
        p[f"_{name}"] = _b(p[col]) & F
        agg = p.groupby(["site_nr", "iso_year"])[f"_{name}"].sum()
        out[name] = out.set_index(["site_nr", "iso_year"]).index.map(agg).astype("Int32")
        out.loc[pre, name] = pd.NA
    out["treatment_subtype_regime"] = np.where(
        pre, "unsubtyped_pre2024", "subtyped_2024plus")

    # --- derived -----------------------------------------------------------
    out["expected_trtrec_weeks_seasonal"] = (
        out.set_index(["site_nr", "iso_year"]).index.map(seasonal_expectation(p)))
    out["trtrec_weeks_per_block"] = (
        out["n_trtrec_weeks_fish"] / out["n_trtrec_blocks"].replace(0, np.nan))
    out["share_counted_weeks_over_limit"] = (
        out["n_counted_weeks_over_limit"] / out["n_weeks_lice_counted"].replace(0, np.nan))
    out["share_springwindow_af_ge_020"] = (
        out["n_springwindow_weeks_af_ge_020"]
        / out["n_springwindow_weeks_counted"].replace(0, np.nan))

    # Eligibility flags, not filters. The analytical threshold is a downstream
    # analysis choice reported as a sensitivity curve.
    out["eligible_burden_rate"] = out["n_weeks_fish_reported"] > 0
    out["eligible_lice_level"] = out["n_weeks_lice_counted"] > 0

    # --- operator (descriptive / robustness only; never a primary FE) ------
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    frame["site_nr"] = frame["site_nr"].astype("Int64")
    op = (frame.dropna(subset=["til_innehavere"])
               .drop_duplicates("site_nr")
               .set_index("site_nr")["til_innehavere"])
    out["operator_licence_holders"] = out["site_nr"].map(op)

    # --- typing ------------------------------------------------------------
    for col, (dtype, _) in Y.SCHEMA.items():
        if col in out.columns:
            out[col] = out[col].astype(dtype)
    return out[list(Y.SCHEMA)].sort_values(["site_nr", "iso_year"]).reset_index(drop=True)


def qa_table(df: pd.DataFrame) -> pd.DataFrame:
    d = df[_b(df["in_rq1_population"])]
    g = d.groupby("iso_year")
    qa = pd.DataFrame({
        "n_locality_years": g.size(),
        "n_localities": g["site_nr"].nunique(),
        "n_weeks_fish_reported": g["n_weeks_fish_reported"].sum(),
        "n_weeks_lice_counted": g["n_weeks_lice_counted"].sum(),
        "n_trtrec_weeks": g["n_trtrec_weeks_fish"].sum(),
        "n_trtrec_medicinal": g["n_trtrec_weeks_medicinal"].sum(),
        "n_trtrec_nonmedicinal": g["n_trtrec_weeks_nonmedicinal"].sum(),
        "n_trtrec_handling": g["n_trtrec_weeks_handling"].sum(),
        "n_trtrec_infeed": g["n_trtrec_weeks_infeed"].sum(),
        "n_zero_fish_years": g["n_weeks_fish_reported"].apply(lambda s: int((s == 0).sum())),
        "n_zero_treatment_years": g.apply(
            lambda x: int(((x["n_trtrec_weeks_fish"] == 0)
                           & (x["n_weeks_fish_reported"] > 0)).sum()),
            include_groups=False),
        "n_null_lice_level": g["lice_af_mean_counted"].apply(lambda s: int(s.isna().sum())),
        "n_counted_gt_fish": g.apply(
            lambda x: int((x["n_weeks_lice_counted"] > x["n_weeks_fish_reported"]).sum()),
            include_groups=False),
        "n_qa_fish_count_conflict": g["n_qa_fish_count_conflict"].sum(),
        "n_qa_treatment_without_fish": g["n_qa_treatment_without_fish"].sum(),
        "n_temp_implausible": g["n_temp_implausible"].sum(),
        "n_with_nytek": g["has_nytek_certificate"].apply(lambda s: int(_b(s).sum())),
        "n_special_purpose": g["is_special_purpose"].apply(lambda s: int(_b(s).sum())),
    }).reset_index()
    for thr in (1, 4, 13, 26):
        qa[f"n_eligible_ge{thr}_fish_weeks"] = g["n_weeks_fish_reported"].apply(
            lambda s, t=thr: int((s >= t).sum())).values
    return qa


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-only", action="store_true",
                    help="validate an existing table without rewriting it")
    args = ap.parse_args()

    panel = pd.read_parquet(PANEL)
    if args.check_only:
        if not OUT.exists():
            raise FileNotFoundError(f"{OUT} does not exist -- build it first")
        df = pd.read_csv(OUT, encoding="utf-8-sig")
        for col, (dtype, _) in Y.SCHEMA.items():
            df[col] = df[col].astype(dtype)
    else:
        df = build(panel)

    inpop = _b(df["in_rq1_population"])
    print(f"Site-year burden: {len(df):,} locality-years "
          f"({int(inpop.sum()):,} in population, "
          f"{df.loc[inpop, 'site_nr'].nunique():,} localities), "
          f"{FROM_YEAR}-{TO_YEAR}")

    warnings = Y.validate(df, panel=panel)
    print("\nHard invariants: PASS")
    if warnings:
        print("Soft checks (reported, not fatal):")
        for w in warnings:
            print(f"  {w}")

    if not args.check_only:
        df.to_csv(OUT, index=False, encoding="utf-8-sig")
        qa = qa_table(df)
        qa.to_csv(OUT_QA, index=False, encoding="utf-8-sig")
        print(f"\nWrote {OUT.relative_to(ROOT)}")
        print(f"Wrote {OUT_QA.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
