"""
Schema contract for the site-week panel.

The panel is thesis-critical, so its shape is declared rather than inferred. This
module holds the column contract and the invariants that must hold for the panel
to be usable. `validate()` raises on violation; it does not clean.

The distinction the contract exists to protect: a null in `adult_female_lice`
means "not counted", and an observed 0.0 means "counted, found none". 2021 alone
contains 25 672 nulls alongside 6 205 observed zeros. Any code that fills one with
the other destroys the outcome.

Checks are split deliberately:

  HARD  correctness invariants. A violation means the build is wrong, or the
        source changed shape. Raises.
  SOFT  data facts that will legitimately change between vintages. Reported into
        the QA table, never raised.
"""

from __future__ import annotations

import pandas as pd

# column -> (pandas dtype, nullable)
SCHEMA: dict[str, tuple[str, bool]] = {
    # --- key ---------------------------------------------------------------
    "site_nr":                  ("Int64", False),
    "iso_year":                 ("Int16", False),
    "iso_week":                 ("Int8", False),
    "weeks_in_iso_year":        ("Int8", False),
    # --- frame -------------------------------------------------------------
    "in_rq1_population":        ("boolean", False),
    "registry_status":          ("string", False),
    "has_nytek_certificate":    ("boolean", True),
    "is_special_purpose":       ("boolean", True),
    # Carried so Phase 2 robustness can exclude selectively (a single purpose,
    # or the offshore HAV locality) rather than all-or-nothing.
    "special_purpose_tokens":   ("string", True),
    "placement_type":           ("string", True),
    # --- source presence ---------------------------------------------------
    "bw_row_present":           ("boolean", False),
    "fish_status":              ("string", False),
    "lice_counted":             ("string", False),
    # --- observed lice -----------------------------------------------------
    "adult_female_lice":        ("Float64", True),
    "mobile_lice":              ("Float64", True),
    "sessile_lice":             ("Float64", True),
    "lice_limit_week":          ("Float64", True),
    "over_limit_reported":      ("boolean", True),
    # --- observed environment ---------------------------------------------
    "sea_temp_c":               ("Float64", True),
    "sea_temp_flag":            ("string", False),
    "production_area_id":       ("Int8", True),
    # --- constructed spell structure --------------------------------------
    "fish_spell_id":            ("Int32", True),
    "week_in_spell":            ("Int16", True),
    # --- constructed treatment (see naming note below) ---------------------
    "treatment_recorded_week":          ("boolean", False),
    "treatment_medicinal_week":         ("boolean", False),
    "treatment_nonmedicinal_week":      ("boolean", False),
    "treatment_bath_week":              ("boolean", False),
    "treatment_feed_week":              ("boolean", False),
    "treatment_mechanical_week":        ("boolean", True),   # null before 2024
    "treatment_thermal_week":           ("boolean", True),   # null before 2024
    "treatment_freshwater_week":        ("boolean", True),   # null before 2024
    "treatment_other_nonmed_week":      ("boolean", True),   # null before 2024
    "treatment_whole_site":             ("boolean", True),
    "treatment_subtype_regime":         ("string", False),
    # Mutually exclusive week classification, for economic bookkeeping only.
    # The burden flags above are deliberately NON-exclusive OR-aggregations and
    # stay that way; this column exists so costs can be attributed without
    # double-counting a week. It is NOT an event count and must not be read as
    # one. Crucially, `handling` must NOT carry a single mortality coefficient:
    # mechanical, thermal, freshwater and bath treatments have materially
    # different biological consequences, and the subtypes that would separate
    # them exist only from 2024.
    "treatment_week_class":             ("string", False),
    "active_substances":                ("string", True),
    # --- diagnostics, never outcomes --------------------------------------
    # Int32, not Int16: per-week values max out at 14, but pandas groupby.sum()
    # preserves the column dtype, so a Phase 2 yearly total silently overflows
    # Int16 at 32767. Caught while building the Phase 1 QA summary.
    "n_treatment_rows_raw":     ("Int32", True),
    "n_treatment_rows_dedup":   ("Int32", True),
    # --- QA markers --------------------------------------------------------
    "qa_orphan_row":            ("boolean", False),
    "qa_fish_count_conflict":   ("boolean", False),
    "qa_treatment_without_fish": ("boolean", False),
}

# `treatment_*_week == False` means "no BarentsWatch treatment record for this
# locality-week". It is NOT evidence that no treatment occurred. Approved naming,
# 2026-09-17. Anything derived from these columns inherits the same reading.
TREATMENT_SEMANTICS = (
    "no treatment record in the BarentsWatch treatment export for this "
    "locality-week; not proof that no treatment occurred"
)

ALLOWED_VALUES: dict[str, set[str]] = {
    "fish_status": {"reported_fish_present", "reported_probably_no_fish", "no_report"},
    "lice_counted": {"yes", "no", "no_report"},
    "sea_temp_flag": {"ok", "implausible_high", "implausible_low", "zero", "missing"},
    "registry_status": {"active", "withdrawn", "unresolved"},
    # The panel retains BarentsWatch-observed localities outside the RQ1
    # population for QA, and some of those are land-based. The marine constraint
    # is therefore conditional on in_rq1_population -- see H11.
    "placement_type": {"SJØ", "HAV", "LAND", "UKJENT"},
    # 2021-2023 non-medicinal rows carry no `Type behandling`; from 2024 they are
    # subtyped. Any mechanical/thermal/freshwater outcome is a 2024-2025 variable.
    "treatment_subtype_regime": {"unsubtyped_pre2024", "subtyped_2024plus"},
    "treatment_week_class": {"no_treatment_record", "handling_only",
                             "infeed_only", "handling_and_infeed", "unresolved"},
}

SUBTYPE_FIRST_YEAR = 2024


class SchemaViolation(AssertionError):
    """A hard invariant failed. The panel must not be written."""


def _fail(msg: str) -> None:
    raise SchemaViolation(msg)


def validate(df: pd.DataFrame) -> list[str]:
    """Run the hard invariants. Raises SchemaViolation. Returns soft warnings."""
    warnings: list[str] = []

    # H1 -- every declared column present, and nothing undeclared
    missing = [c for c in SCHEMA if c not in df.columns]
    if missing:
        _fail(f"H1 missing declared columns: {missing}")
    extra = [c for c in df.columns if c not in SCHEMA]
    if extra:
        _fail(f"H1 undeclared columns present: {extra}")

    # H2 -- declared dtypes
    for col, (dtype, _) in SCHEMA.items():
        if str(df[col].dtype) != dtype:
            _fail(f"H2 {col}: dtype {df[col].dtype}, contract says {dtype}")

    # H3 -- no object columns leaking through
    obj = [c for c in df.columns if df[c].dtype == object]
    if obj:
        _fail(f"H3 object-dtype columns (declare as string/category): {obj}")

    # H4 -- non-nullable columns carry no nulls
    for col, (_, nullable) in SCHEMA.items():
        if not nullable and df[col].isna().any():
            _fail(f"H4 {col} is declared non-nullable but has "
                  f"{int(df[col].isna().sum())} nulls")

    # H5 -- primary key unique
    key = ["site_nr", "iso_year", "iso_week"]
    n_dup = int(df.duplicated(key).sum())
    if n_dup:
        _fail(f"H5 {n_dup} duplicate (site_nr, iso_year, iso_week) rows")

    # H6 -- categorical vocabularies
    for col, allowed in ALLOWED_VALUES.items():
        seen = set(df[col].dropna().unique())
        if not seen <= allowed:
            _fail(f"H6 {col}: unexpected values {sorted(seen - allowed)}")

    # H7 -- null lice counts iff not counted. The single most important
    # invariant in the panel: null must never be read as zero.
    counted = df["lice_counted"].eq("yes")
    for col in ("adult_female_lice", "mobile_lice", "sessile_lice"):
        bad = int((df[col].isna() & counted).sum())
        if bad:
            _fail(f"H7 {col}: {bad} rows counted but null")
    bad = int((df["adult_female_lice"].notna() & ~counted).sum())
    if bad:
        _fail(f"H7 adult_female_lice: {bad} rows not counted but non-null")

    # H8 -- week within the ISO calendar for its year
    if not df["iso_week"].between(1, 53).all():
        _fail("H8 iso_week outside 1-53")
    over = int((df["iso_week"] > df["weeks_in_iso_year"]).sum())
    if over:
        _fail(f"H8 {over} rows with iso_week beyond weeks_in_iso_year")

    # H9 -- subtype columns null exactly before the reporting change
    pre = df["iso_year"] < SUBTYPE_FIRST_YEAR
    for col in ("treatment_mechanical_week", "treatment_thermal_week",
                "treatment_freshwater_week", "treatment_other_nonmed_week"):
        leaked = int(df.loc[pre, col].notna().sum())
        if leaked:
            _fail(f"H9 {col}: {leaked} non-null rows before {SUBTYPE_FIRST_YEAR}; "
                  "Type behandling is unsubtyped there, so these must be null, not False")
        gap = int(df.loc[~pre, col].isna().sum())
        if gap:
            _fail(f"H9 {col}: {gap} null rows from {SUBTYPE_FIRST_YEAR} onward")

    # H10 -- production area constant within locality
    varying = (df.dropna(subset=["production_area_id"])
                 .groupby("site_nr")["production_area_id"].nunique())
    n_var = int((varying > 1).sum())
    if n_var:
        _fail(f"H10 {n_var} localities change production area across years")

    # H11 -- the marine constraint, applied where it actually binds. The panel
    # may carry land-based localities for QA, but none of them may be inside the
    # RQ1 population.
    inpop = df["in_rq1_population"].fillna(False).astype(bool)
    bad_place = df.loc[inpop & ~df["placement_type"].isin(["SJØ", "HAV"]), "placement_type"]
    if len(bad_place):
        _fail(f"H11 {len(bad_place)} in-population rows with non-marine "
              f"placement_type: {sorted(bad_place.dropna().unique())}")

    # H12 -- the classification must be exhaustive against the treatment flag
    cls = df["treatment_week_class"]
    trt = df["treatment_recorded_week"].fillna(False).astype(bool)
    if int((trt & cls.eq("no_treatment_record")).sum()):
        _fail("H12 treatment weeks classified as no_treatment_record")
    if int((~trt & ~cls.eq("no_treatment_record")).sum()):
        _fail("H12 non-treatment weeks given a treatment class")

    # --- soft checks -------------------------------------------------------
    conflict = int(df["qa_fish_count_conflict"].sum())
    if conflict:
        warnings.append(f"S1 {conflict} rows report probably-no-fish yet lice counted")
    orphan = int(df["qa_orphan_row"].sum())
    if orphan:
        warnings.append(f"S2 {orphan} orphan rows with no locality metadata")
    twf = int(df["qa_treatment_without_fish"].sum())
    if twf:
        warnings.append(f"S3 {twf} treatment weeks in weeks flagged probably-no-fish")
    for flag in ("implausible_high", "implausible_low", "zero"):
        n = int(df["sea_temp_flag"].eq(flag).sum())
        if n:
            warnings.append(f"S4 {n} sea_temp_c rows flagged {flag}")
    n_land = int((~inpop & df["placement_type"].eq("LAND")).sum())
    if n_land:
        warnings.append(f"S6 {n_land} out-of-population rows on land-based localities "
                        "that nonetheless report to BarentsWatch")
    n_unres_cls = int(df["treatment_week_class"].eq("unresolved").sum())
    if n_unres_cls:
        warnings.append(f"S7 {n_unres_cls} treatment weeks resolve to neither "
                        "handling nor in-feed")
    unres = int(df["registry_status"].eq("unresolved").sum())
    if unres:
        warnings.append(f"S5 {unres} rows on localities absent from both registry layers")
    return warnings
