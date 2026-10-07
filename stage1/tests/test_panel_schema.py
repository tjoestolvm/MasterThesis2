"""
Unit tests for the site-week panel contract.

These run on small synthetic frames, not on the real panel: they test that the
contract catches the specific failure modes the Phase 1 audits identified, which
is something a passing real build cannot demonstrate.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.build import panel_schema as S
from src.build.site_week_panel import iso_weeks_in_year


def _minimal(n: int = 2) -> pd.DataFrame:
    """A panel that satisfies every hard invariant."""
    return pd.DataFrame({
        "site_nr": pd.array([10029, 10029][:n], dtype="Int64"),
        "iso_year": pd.array([2025, 2025][:n], dtype="Int16"),
        "iso_week": pd.array([1, 2][:n], dtype="Int8"),
        "weeks_in_iso_year": pd.array([52, 52][:n], dtype="Int8"),
        "in_rq1_population": pd.array([True, True][:n], dtype="boolean"),
        "registry_status": pd.array(["active", "active"][:n], dtype="string"),
        "has_nytek_certificate": pd.array([True, True][:n], dtype="boolean"),
        "is_special_purpose": pd.array([False, False][:n], dtype="boolean"),
        "special_purpose_tokens": pd.array([None, None][:n], dtype="string"),
        "placement_type": pd.array(["SJØ", "SJØ"][:n], dtype="string"),
        "bw_row_present": pd.array([True, True][:n], dtype="boolean"),
        "fish_status": pd.array(["reported_fish_present"] * n, dtype="string"),
        "lice_counted": pd.array(["yes", "no"][:n], dtype="string"),
        "adult_female_lice": pd.array([0.0, None][:n], dtype="Float64"),
        "mobile_lice": pd.array([0.1, None][:n], dtype="Float64"),
        "sessile_lice": pd.array([0.2, None][:n], dtype="Float64"),
        "lice_limit_week": pd.array([0.5, 0.5][:n], dtype="Float64"),
        "over_limit_reported": pd.array([False, None][:n], dtype="boolean"),
        "sea_temp_c": pd.array([8.0, 8.1][:n], dtype="Float64"),
        "sea_temp_flag": pd.array(["ok", "ok"][:n], dtype="string"),
        "production_area_id": pd.array([6, 6][:n], dtype="Int8"),
        "fish_spell_id": pd.array([1, 1][:n], dtype="Int32"),
        "week_in_spell": pd.array([1, 2][:n], dtype="Int16"),
        "treatment_recorded_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_medicinal_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_nonmedicinal_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_bath_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_feed_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_mechanical_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_thermal_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_freshwater_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_other_nonmed_week": pd.array([False, False][:n], dtype="boolean"),
        "treatment_whole_site": pd.array([None, None][:n], dtype="boolean"),
        "treatment_subtype_regime": pd.array(["subtyped_2024plus"] * n, dtype="string"),
        "treatment_week_class": pd.array(["no_treatment_record"] * n, dtype="string"),
        "active_substances": pd.array([None, None][:n], dtype="string"),
        "n_treatment_rows_raw": pd.array([None, None][:n], dtype="Int32"),
        "n_treatment_rows_dedup": pd.array([None, None][:n], dtype="Int32"),
        "qa_orphan_row": pd.array([False, False][:n], dtype="boolean"),
        "qa_fish_count_conflict": pd.array([False, False][:n], dtype="boolean"),
        "qa_treatment_without_fish": pd.array([False, False][:n], dtype="boolean"),
    })[list(S.SCHEMA)]


def test_minimal_panel_passes():
    assert S.validate(_minimal()) == []


def test_observed_zero_is_not_null():
    """A counted zero must survive. This is the invariant the whole panel exists for."""
    df = _minimal()
    assert df.loc[0, "adult_female_lice"] == 0.0
    assert df.loc[0, "lice_counted"] == "yes"
    assert pd.isna(df.loc[1, "adult_female_lice"])
    assert df.loc[1, "lice_counted"] == "no"
    assert S.validate(df) == []


def test_null_lice_while_counted_fails():
    df = _minimal()
    df.loc[0, "adult_female_lice"] = None
    with pytest.raises(S.SchemaViolation, match="H7"):
        S.validate(df)


def test_lice_value_while_not_counted_fails():
    df = _minimal()
    df.loc[1, "adult_female_lice"] = 0.3
    with pytest.raises(S.SchemaViolation, match="H7"):
        S.validate(df)


def test_duplicate_key_fails():
    df = _minimal()
    df.loc[1, "iso_week"] = 1
    with pytest.raises(S.SchemaViolation, match="H5"):
        S.validate(df)


def test_unexpected_categorical_fails():
    df = _minimal()
    df.loc[0, "fish_status"] = "fish_present"  # plausible-looking, not allowed
    with pytest.raises(S.SchemaViolation, match="H6"):
        S.validate(df)


def test_subtype_leak_before_2024_fails():
    """Mechanical/thermal/freshwater must be null, not False, before 2024."""
    df = _minimal()
    df["iso_year"] = pd.array([2023, 2023], dtype="Int16")
    df["treatment_subtype_regime"] = pd.array(
        ["unsubtyped_pre2024"] * 2, dtype="string")
    with pytest.raises(S.SchemaViolation, match="H9"):
        S.validate(df)


def test_subtype_null_before_2024_passes():
    df = _minimal()
    df["iso_year"] = pd.array([2023, 2023], dtype="Int16")
    df["treatment_subtype_regime"] = pd.array(
        ["unsubtyped_pre2024"] * 2, dtype="string")
    for c in ("treatment_mechanical_week", "treatment_thermal_week",
              "treatment_freshwater_week", "treatment_other_nonmed_week"):
        df[c] = pd.array([None, None], dtype="boolean")
    assert S.validate(df) == []


def test_week_beyond_iso_year_fails():
    df = _minimal()
    df.loc[0, "iso_week"] = 53  # 2025 has 52 ISO weeks
    with pytest.raises(S.SchemaViolation, match="H8"):
        S.validate(df)


def test_production_area_must_be_constant_within_locality():
    df = _minimal()
    df.loc[1, "production_area_id"] = 7
    with pytest.raises(S.SchemaViolation, match="H10"):
        S.validate(df)


def test_object_dtype_rejected():
    df = _minimal()
    df["registry_status"] = df["registry_status"].astype(object)
    with pytest.raises(S.SchemaViolation):
        S.validate(df)


def test_soft_checks_report_not_raise():
    df = _minimal()
    df.loc[0, "qa_fish_count_conflict"] = True
    df.loc[0, "sea_temp_flag"] = "implausible_high"
    warnings = S.validate(df)
    assert any("S1" in w for w in warnings)
    assert any("implausible_high" in w for w in warnings)


@pytest.mark.parametrize("year,expected", [
    (2020, 53), (2021, 52), (2022, 52), (2023, 52),
    (2024, 52), (2025, 52), (2026, 53),
])
def test_iso_weeks_in_year(year, expected):
    """The hard-coded toweek=52 would have silently dropped week 53 in 2020/2026."""
    assert iso_weeks_in_year(year) == expected
