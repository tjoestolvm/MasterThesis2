"""
Schema contract for the site-year burden table.

Same discipline as `panel_schema.py`: declared dtypes, hard invariants that raise,
soft checks that go to QA. Y-numbering distinguishes these from the panel's H-checks.

Two things this contract exists to protect, both found the hard way:

1. **Nullable aggregation fabricates zeros.** On an all-NA nullable boolean group,
   pandas `groupby().sum()` returns 0 and `groupby().any()` returns False. Neither
   returns NA. On this panel a naive aggregation manufactures 2918 locality-years
   of "zero mechanical treatments" for 2021-2023, where the source simply does not
   subtype non-medicinal treatments at all. That is a fabricated three-year zero
   series that reads as a real trend. Y7 catches it.

2. **Totals must reconcile to the panel.** Y4 asserts that the site-year sums equal
   the week-level counts. It catches essentially every aggregation bug at once.
"""

from __future__ import annotations

import pandas as pd

SUBTYPE_FIRST_YEAR = 2024

# Quantile interpolation is a choice, not a default. p90 on a locality-year with
# 20 counted weeks interpolates between the 2nd and 3rd largest values, and the
# measured split-half reliability of p90 (0.746) against p75 (0.885) shows it matters.
QUANTILE_INTERPOLATION = "linear"

SCHEMA: dict[str, tuple[str, bool]] = {
    # --- key -------------------------------------------------------------
    "site_nr":                      ("Int64", False),
    "iso_year":                     ("Int16", False),
    # --- frame attributes (inherited, never recomputed) -------------------
    "in_rq1_population":            ("boolean", False),
    "registry_status":              ("string", False),
    "has_nytek_certificate":        ("boolean", True),
    "is_special_purpose":           ("boolean", True),
    "special_purpose_tokens":       ("string", True),
    "placement_type":               ("string", True),
    "production_area_id":           ("Int8", True),
    "operator_licence_holders":     ("string", True),
    # --- exposure --------------------------------------------------------
    "weeks_in_iso_year":            ("Int8", False),
    "n_weeks_registered":           ("Int16", False),
    "n_weeks_bw_row":               ("Int16", False),
    "n_weeks_fish_reported":        ("Int16", False),
    "n_weeks_lice_counted":         ("Int16", False),
    "eligible_burden_rate":         ("boolean", False),
    "eligible_lice_level":          ("boolean", False),
    # --- PRIMARY family 1: treatment-week burden -------------------------
    "n_trtrec_weeks_fish":          ("Int32", False),
    # --- PRIMARY family 2: adult-female lice level -----------------------
    "lice_af_mean_counted":         ("Float64", True),
    # --- secondary: treatment splits (all five years) --------------------
    "n_trtrec_weeks_medicinal":     ("Int32", False),
    "n_trtrec_weeks_nonmedicinal":  ("Int32", False),
    "n_trtrec_weeks_handling":      ("Int32", False),
    "n_trtrec_weeks_infeed":        ("Int32", False),
    # --- secondary: subtyped, 2024-2025 ONLY, null before ----------------
    "n_trtrec_weeks_mechanical":    ("Int32", True),
    "n_trtrec_weeks_thermal":       ("Int32", True),
    "n_trtrec_weeks_freshwater":    ("Int32", True),
    "n_trtrec_weeks_other_nonmed":  ("Int32", True),
    "treatment_subtype_regime":     ("string", False),
    # Mutually exclusive partition of treatment weeks, for economic bookkeeping.
    # These three sum exactly to n_trtrec_weeks_fish (Y11). Do not apply one
    # mortality coefficient to the handling category: mechanical, thermal,
    # freshwater and bath differ materially, and the subtypes that separate them
    # exist only from 2024.
    "n_weeks_handling_only":        ("Int32", False),
    "n_weeks_infeed_only":          ("Int32", False),
    "n_weeks_handling_and_infeed":  ("Int32", False),
    # Whole-site vs partial-site treatment weeks. Needed to test whether locality
    # capacity predicts treatment WEEKS through operation duration -- a large
    # multi-cage site takes more weeks to delouse in full -- rather than through
    # lice pressure. Without this the MTB coefficient is not interpretable.
    "n_trtrec_weeks_whole_site":    ("Int32", False),
    # --- secondary: lice distribution ------------------------------------
    "lice_af_median_counted":       ("Float64", True),
    "lice_af_p75_counted":          ("Float64", True),
    "lice_af_p90_counted":          ("Float64", True),
    "lice_af_max_counted":          ("Float64", True),
    # Mobile stages (preadult + adult male) are a secondary OUTCOME: motile,
    # feeding stages that drive skin damage and osmoregulatory stress, and a
    # leading indicator since preadults become adult females within 1-2 weeks in
    # summer. Total motile is the internationally comparable metric.
    "lice_mobile_mean_counted":     ("Float64", True),
    "lice_total_motile_mean_counted": ("Float64", True),
    # --- secondary: threshold exceedance ---------------------------------
    "n_counted_weeks_over_limit":   ("Int32", False),
    "share_counted_weeks_over_limit": ("Float64", True),
    "n_springwindow_weeks_counted": ("Int32", False),
    "n_springwindow_weeks_af_ge_020": ("Int32", False),
    "share_springwindow_af_ge_020": ("Float64", True),
    # --- cycle phase (for the endogeneity diagnostics) -------------------
    "mean_week_in_spell":           ("Float64", True),
    "share_fish_weeks_spell_1_12":  ("Float64", True),
    "n_spells_touching_year":       ("Int16", False),
    # --- seasonal composition (replaces the rejected SMR) ----------------
    "expected_trtrec_weeks_seasonal": ("Float64", True),
    # --- diagnostics, never outcomes -------------------------------------
    # Sessile (copepodid + chalimus I-II) is NOT an outcome and NOT a predictor.
    # Biological review 2026-09-17 rejected the external-infection-pressure
    # reading on three independent grounds: residence time in the category varies
    # about fivefold across 4-14 C so the count is temperature-integrated rather
    # than a settlement measure; treatments do reduce attached stages (freshwater
    # and in-feed target them directly) and in any case remove the adult females
    # supplying the farm's own settlement; and only 9-19% of chalimus present are
    # actually counted, with a farm-specific efficiency that is a site fixed
    # effect confounded with exactly what RQ1 estimates. Retained solely as a
    # counting-effort diagnostic.
    "lice_sessile_mean_counted":    ("Float64", True),
    "share_counted_weeks_sessile_zero_given_af_pos": ("Float64", True),
    "n_trtrec_blocks":              ("Int32", False),
    "trtrec_weeks_per_block":       ("Float64", True),
    "n_treatment_rows_raw":         ("Int32", True),
    "n_treatment_rows_dedup":       ("Int32", True),
    # --- QA counts --------------------------------------------------------
    "n_qa_fish_count_conflict":     ("Int32", False),
    "n_qa_orphan_row":              ("Int32", False),
    "n_qa_treatment_without_fish":  ("Int32", False),
    "n_temp_implausible":           ("Int32", False),
}

ALLOWED_VALUES: dict[str, set[str]] = {
    "registry_status": {"active", "withdrawn", "unresolved"},
    "placement_type": {"SJØ", "HAV", "LAND", "UKJENT"},
    "treatment_subtype_regime": {"unsubtyped_pre2024", "subtyped_2024plus"},
}

# `n_trtrec_*` means "weeks with a BarentsWatch treatment RECORD". A zero is the
# absence of a record, not evidence that no treatment occurred. Inherited from the
# panel; see panel_schema.TREATMENT_SEMANTICS.
TREATMENT_SEMANTICS = (
    "weeks with a BarentsWatch treatment record; a zero means no record, "
    "not that no treatment occurred"
)


class SchemaViolation(AssertionError):
    """A hard invariant failed. The table must not be written."""


def _fail(msg: str) -> None:
    raise SchemaViolation(msg)


def validate(df: pd.DataFrame, panel: pd.DataFrame | None = None) -> list[str]:
    """Hard invariants raise; soft findings are returned."""
    warnings: list[str] = []

    # Y1 -- column contract and dtypes
    missing = [c for c in SCHEMA if c not in df.columns]
    if missing:
        _fail(f"Y1 missing declared columns: {missing}")
    extra = [c for c in df.columns if c not in SCHEMA]
    if extra:
        _fail(f"Y1 undeclared columns present: {extra}")
    for col, (dtype, _) in SCHEMA.items():
        if str(df[col].dtype) != dtype:
            _fail(f"Y1 {col}: dtype {df[col].dtype}, contract says {dtype}")
    obj = [c for c in df.columns if df[c].dtype == object]
    if obj:
        _fail(f"Y1 object-dtype columns: {obj}")

    # Y2 -- primary key
    if int(df.duplicated(["site_nr", "iso_year"]).sum()):
        _fail("Y2 duplicate (site_nr, iso_year) rows")

    # Y3 -- non-nullable columns carry no nulls
    for col, (_, nullable) in SCHEMA.items():
        if not nullable and df[col].isna().any():
            _fail(f"Y3 {col} declared non-nullable but has "
                  f"{int(df[col].isna().sum())} nulls")

    # Y4 -- totals reconcile to the week-level panel. The single most valuable
    # invariant: it catches every aggregation bug at once.
    if panel is not None:
        pop = panel[panel["in_rq1_population"].fillna(False).astype(bool)]
        checks = {
            "n_weeks_fish_reported":
                int(pop["fish_status"].eq("reported_fish_present").sum()),
            "n_weeks_lice_counted":
                int(pop["lice_counted"].eq("yes").sum()),
            "n_trtrec_weeks_fish": int(
                (pop["treatment_recorded_week"].fillna(False).astype(bool)
                 & pop["fish_status"].eq("reported_fish_present")).sum()),
        }
        inpop = df[df["in_rq1_population"].fillna(False).astype(bool)]
        for col, expected in checks.items():
            got = int(inpop[col].sum())
            if got != expected:
                _fail(f"Y4 {col}: site-year total {got} != panel total {expected}")
        if len(inpop) != pop.groupby(["site_nr", "iso_year"]).ngroups:
            _fail("Y4 in-population locality-year count does not match the panel")

    # Y5 -- counts cannot exceed their exposure
    if int((df["n_trtrec_weeks_fish"] > df["n_weeks_fish_reported"]).sum()):
        _fail("Y5 n_trtrec_weeks_fish exceeds n_weeks_fish_reported")
    if int((df["n_counted_weeks_over_limit"] > df["n_weeks_lice_counted"]).sum()):
        _fail("Y5 n_counted_weeks_over_limit exceeds n_weeks_lice_counted")
    for col in ("n_trtrec_weeks_medicinal", "n_trtrec_weeks_nonmedicinal",
                "n_trtrec_weeks_handling", "n_trtrec_weeks_infeed"):
        if int((df[col] > df["n_trtrec_weeks_fish"]).sum()):
            _fail(f"Y5 {col} exceeds n_trtrec_weeks_fish")
    # Medicinal and non-medicinal are OR-aggregations, not a partition: a week
    # with both kinds of record counts in both. Their sum must therefore be at
    # least the total, never less.
    if int((df["n_trtrec_weeks_medicinal"] + df["n_trtrec_weeks_nonmedicinal"]
            < df["n_trtrec_weeks_fish"]).sum()):
        _fail("Y5 medicinal + non-medicinal is less than the treatment-week total")
    if int((df["n_trtrec_weeks_whole_site"] > df["n_trtrec_weeks_fish"]).sum()):
        _fail("Y5 n_trtrec_weeks_whole_site exceeds n_trtrec_weeks_fish")
    if int((df["n_springwindow_weeks_af_ge_020"]
            > df["n_springwindow_weeks_counted"]).sum()):
        _fail("Y5 spring-window exceedances exceed spring-window counted weeks")

    # Y6 -- blocks share the treatment weeks' risk set, so they can never exceed it
    if int((df["n_trtrec_blocks"] > df["n_trtrec_weeks_fish"]).sum()):
        _fail("Y6 n_trtrec_blocks exceeds n_trtrec_weeks_fish -- the block run and "
              "the treatment count are being computed over different risk sets")

    # Y11 -- the exclusive classes partition the treatment weeks exactly
    part = (df["n_weeks_handling_only"] + df["n_weeks_infeed_only"]
            + df["n_weeks_handling_and_infeed"])
    if int((part != df["n_trtrec_weeks_fish"]).sum()):
        _fail("Y11 handling_only + infeed_only + handling_and_infeed does not "
              "equal n_trtrec_weeks_fish")

    # Y7 -- subtyped outcomes null before 2024, never zero. This is the fabricated
    # -zero check; see the module docstring.
    pre = df["iso_year"] < SUBTYPE_FIRST_YEAR
    for col in ("n_trtrec_weeks_mechanical", "n_trtrec_weeks_thermal",
                "n_trtrec_weeks_freshwater", "n_trtrec_weeks_other_nonmed"):
        leaked = int(df.loc[pre, col].notna().sum())
        if leaked:
            _fail(f"Y7 {col}: {leaked} non-null rows before {SUBTYPE_FIRST_YEAR}. "
                  "Type behandling is unsubtyped there; a zero would be fabricated.")
        gap = int(df.loc[~pre, col].isna().sum())
        if gap:
            _fail(f"Y7 {col}: {gap} null rows from {SUBTYPE_FIRST_YEAR} onward")

    # Y8 -- rate/level outcomes null exactly when their denominator is zero
    if int((df["lice_af_mean_counted"].notna()
            & df["n_weeks_lice_counted"].eq(0)).sum()):
        _fail("Y8 lice level present with zero counted weeks")
    if int((df["lice_af_mean_counted"].isna()
            & df["n_weeks_lice_counted"].gt(0)).sum()):
        _fail("Y8 lice level missing despite counted weeks")

    # Y9 -- categorical vocabularies
    for col, allowed in ALLOWED_VALUES.items():
        seen = set(df[col].dropna().unique())
        if not seen <= allowed:
            _fail(f"Y9 {col}: unexpected values {sorted(seen - allowed)}")

    # Y10 -- in-population rows are marine (mirrors panel H11)
    inpop = df["in_rq1_population"].fillna(False).astype(bool)
    bad = df.loc[inpop & ~df["placement_type"].isin(["SJØ", "HAV"]), "placement_type"]
    if len(bad):
        _fail(f"Y10 {len(bad)} in-population rows with non-marine placement_type")

    # ---- soft checks ------------------------------------------------------
    # Counted weeks CAN exceed fish-reported weeks. This is not a defect: a
    # restocking week is counted before BarentsWatch's own `Trolig uten fisk`
    # inference catches up. Classified, reported, never repaired. See
    # docs/REBUILD_DECISIONS.md 2026-09-17.
    n_excess = int((df["n_weeks_lice_counted"] > df["n_weeks_fish_reported"]).sum())
    if n_excess:
        warnings.append(
            f"YS1 {n_excess} locality-years where counted weeks exceed "
            f"fish-reported weeks (restock-transition weeks; max excess "
            f"{int((df['n_weeks_lice_counted'] - df['n_weeks_fish_reported']).max())})")
    for col, label in (("n_qa_fish_count_conflict", "fish/count conflict weeks"),
                       ("n_qa_orphan_row", "orphan rows"),
                       ("n_qa_treatment_without_fish", "treatment weeks without fish"),
                       ("n_temp_implausible", "implausible temperature weeks")):
        n = int(df[col].sum())
        if n:
            warnings.append(f"YS2 {n} {label}")
    n_zero_fish = int((df["n_weeks_fish_reported"] == 0).sum())
    if n_zero_fish:
        warnings.append(f"YS3 {n_zero_fish} locality-years with no fish-reported "
                        "weeks (retained, rate outcomes null)")
    return warnings
