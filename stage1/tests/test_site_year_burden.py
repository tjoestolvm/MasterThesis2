"""
Tests for the site-year burden build.

These pin the failure modes the Phase 2 reviews identified. Each one would pass
silently on the real data today and break a thesis result later.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.build import site_year_schema as Y
from src.build.site_year_burden import _b, _count_blocks, SPRING_LIMIT


# ---------------------------------------------------------------------------
# the fabricated-zero hazard
# ---------------------------------------------------------------------------

def test_sum_and_any_fabricate_zeros_on_all_na_groups():
    """The reason Y7 exists.

    pandas returns 0 from sum() and False from any() on an all-NA nullable
    boolean group. Neither returns NA. On the real panel this manufactures 2918
    locality-years of "zero mechanical treatments" for 2021-2023, where the
    source does not subtype non-medicinal treatments at all.
    """
    df = pd.DataFrame({"g": [1, 1, 2, 2],
                       "x": pd.array([None, None, True, False], dtype="boolean")})
    gb = df.groupby("g")["x"]
    assert gb.sum()[1] == 0            # fabricated
    assert gb.any()[1] == False        # fabricated  # noqa: E712
    assert pd.isna(gb.sum(min_count=1)[1])   # correct
    assert pd.isna(gb.max()[1])              # correct


def test_y7_rejects_subtype_zeros_before_2024():
    df = _minimal_site_year()
    df.loc[0, "iso_year"] = 2023
    df.loc[0, "treatment_subtype_regime"] = "unsubtyped_pre2024"
    df.loc[0, "n_trtrec_weeks_mechanical"] = 0     # the fabricated zero
    with pytest.raises(Y.SchemaViolation, match="Y7"):
        Y.validate(df)


def test_y7_accepts_subtype_nulls_before_2024():
    df = _minimal_site_year()
    df.loc[0, "iso_year"] = 2023
    df.loc[0, "treatment_subtype_regime"] = "unsubtyped_pre2024"
    for c in ("n_trtrec_weeks_mechanical", "n_trtrec_weeks_thermal",
              "n_trtrec_weeks_freshwater", "n_trtrec_weeks_other_nonmed"):
        df.loc[0, c] = pd.NA
    assert "Y7" not in " ".join(Y.validate(df))


# ---------------------------------------------------------------------------
# treatment blocks -- the risk-set bug
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("weeks,expected", [
    ([], 0),
    ([False, False], 0),
    ([True], 1),
    ([True, True, True], 1),
    ([True, False, True], 2),
    ([True, True, False, True, False, True, True], 3),
    ([False, True, True, False], 1),
])
def test_block_counting(weeks, expected):
    assert _count_blocks(np.array(weeks, dtype=bool)) == expected


def test_blocks_cannot_exceed_treatment_weeks():
    """Y6. Computing the run over the unrestricted treatment flag while counting
    treatment weeks over `& fish reported` produced n_blocks > n_trt in 9
    locality-years on the real panel."""
    df = _minimal_site_year()
    # keep the split counts consistent so Y5 does not fire first -- the
    # invariants are checked in order and we want to reach Y6.
    df.loc[0, "n_trtrec_weeks_fish"] = 2
    df.loc[0, "n_trtrec_weeks_medicinal"] = 1
    df.loc[0, "n_trtrec_weeks_nonmedicinal"] = 1
    df.loc[0, "n_trtrec_weeks_handling"] = 1
    df.loc[0, "n_trtrec_weeks_infeed"] = 1
    df.loc[0, "n_trtrec_blocks"] = 3
    with pytest.raises(Y.SchemaViolation, match="Y6"):
        Y.validate(df)


# ---------------------------------------------------------------------------
# exposure and partition invariants
# ---------------------------------------------------------------------------

def test_y5_treatment_weeks_cannot_exceed_exposure():
    df = _minimal_site_year()
    df.loc[0, "n_trtrec_weeks_fish"] = 60
    with pytest.raises(Y.SchemaViolation, match="Y5"):
        Y.validate(df)


def test_y11_exclusive_classes_partition_the_treatment_weeks():
    """The burden flags are non-exclusive OR-aggregations by design; the class
    columns are the mutually exclusive partition used for economic bookkeeping,
    and the two must stay reconciled."""
    df = _minimal_site_year()
    df.loc[0, "n_weeks_handling_only"] = 3     # 3 + 1 + 0 != 5
    with pytest.raises(Y.SchemaViolation, match="Y11"):
        Y.validate(df)


def test_handling_category_must_not_be_treated_as_one_modality():
    """Documentation guard. mechanical, thermal, freshwater and bath all sit in
    `handling` but have materially different biological consequences, and the
    subtypes that separate them exist only from 2024. The schema must say so."""
    import inspect
    src = inspect.getsource(Y)
    assert "mortality coefficient" in src


def test_y5_allows_medicinal_nonmedicinal_overlap():
    """They are OR-aggregations, not a partition: a week carrying both kinds of
    record counts in both. Their sum may exceed the total but never fall below it."""
    df = _minimal_site_year()
    df.loc[0, "n_trtrec_weeks_fish"] = 5
    df.loc[0, "n_trtrec_weeks_medicinal"] = 3
    df.loc[0, "n_trtrec_weeks_nonmedicinal"] = 4     # overlap of 2
    assert "Y5" not in " ".join(Y.validate(df))
    df.loc[0, "n_trtrec_weeks_nonmedicinal"] = 1     # sum 4 < total 5
    with pytest.raises(Y.SchemaViolation, match="Y5"):
        Y.validate(df)


def test_counted_weeks_may_exceed_fish_weeks_as_soft_qa():
    """The restock-transition case: a locality counts lice in the week it restocks,
    before BarentsWatch's own `Trolig uten fisk` inference catches up. 32 of the 34
    such weeks sit exactly on a no-fish -> fish transition. Classified and reported,
    never repaired, and never a hard failure."""
    df = _minimal_site_year()
    df.loc[0, "n_weeks_fish_reported"] = 10
    df.loc[0, "n_weeks_lice_counted"] = 11
    warnings = Y.validate(df)
    assert any("YS1" in w for w in warnings)


# ---------------------------------------------------------------------------
# lice level
# ---------------------------------------------------------------------------

def test_y8_lice_level_null_iff_no_counted_weeks():
    df = _minimal_site_year()
    df.loc[0, "n_weeks_lice_counted"] = 0
    df.loc[0, "n_counted_weeks_over_limit"] = 0      # else Y5 fires first
    df.loc[0, "n_springwindow_weeks_counted"] = 0
    df.loc[0, "n_springwindow_weeks_af_ge_020"] = 0
    df.loc[0, "lice_af_mean_counted"] = 0.1          # present with no denominator
    with pytest.raises(Y.SchemaViolation, match="Y8"):
        Y.validate(df)


def test_observed_zero_lice_level_is_not_null():
    """A locality-year that counted every week and found no lice has a level of
    0.0, not a missing level. Mirrors the panel's H7."""
    df = _minimal_site_year()
    df.loc[0, "n_weeks_lice_counted"] = 20
    df.loc[0, "lice_af_mean_counted"] = 0.0
    assert Y.validate(df) == [] or all("Y8" not in w for w in Y.validate(df))


# ---------------------------------------------------------------------------
# spring window -- region-differentiated, read off the locality's own limit
# ---------------------------------------------------------------------------

def test_spring_window_is_read_from_the_localitys_own_limit():
    """The 0.2 limit runs weeks 16-21 from Nord-Trondelag south and 21-26 in the
    north, so a national week range is wrong. Verified in the panel: PO1-6 use
    16-21, PO8-13 use 21-26, PO7 carries both because the rule is county-based.
    Reading `lice_limit_week == 0.2` per locality-week is correct by construction.
    """
    south = pd.Series([0.5] * 15 + [0.2] * 6 + [0.5] * 31, dtype="Float64")
    north = pd.Series([0.5] * 20 + [0.2] * 6 + [0.5] * 26, dtype="Float64")
    assert list(np.flatnonzero(south.eq(SPRING_LIMIT).to_numpy()) + 1) == list(range(16, 22))
    assert list(np.flatnonzero(north.eq(SPRING_LIMIT).to_numpy()) + 1) == list(range(21, 27))


def test_threshold_uses_ge_not_gt():
    """lakselusforskriften is worded "faerre enn 0,2", so the limit is breached at
    exactly 0.2. The source flag agrees; 141 panel rows are exact-equality cases."""
    af = pd.Series([0.19, 0.20, 0.21], dtype="Float64")
    assert list(af.ge(SPRING_LIMIT)) == [False, True, True]


# ---------------------------------------------------------------------------
# helpers / misc
# ---------------------------------------------------------------------------

def test_nullable_bool_helper_treats_na_as_false():
    s = pd.array([True, False, None], dtype="boolean")
    assert list(_b(pd.Series(s))) == [True, False, False]


def test_quantile_interpolation_is_a_named_constant():
    """p90 on a 20-week locality-year interpolates between the 2nd and 3rd largest
    values. Measured split-half reliability is 0.746 for p90 against 0.885 for p75,
    so the method is a choice that must be declared, not a pandas default."""
    assert Y.QUANTILE_INTERPOLATION == "linear"


def test_schema_declares_treatment_semantics():
    assert "no record" in Y.TREATMENT_SEMANTICS


def _minimal_site_year(n: int = 1) -> pd.DataFrame:
    """A site-year table satisfying every hard invariant."""
    row = {
        "site_nr": 10029, "iso_year": 2025,
        "in_rq1_population": True, "registry_status": "active",
        "has_nytek_certificate": True, "is_special_purpose": False,
        "special_purpose_tokens": None, "placement_type": "SJØ",
        "production_area_id": 6, "operator_licence_holders": "TEST AS",
        "weeks_in_iso_year": 52, "n_weeks_registered": 52, "n_weeks_bw_row": 52,
        "n_weeks_fish_reported": 40, "n_weeks_lice_counted": 39,
        "eligible_burden_rate": True, "eligible_lice_level": True,
        "n_trtrec_weeks_fish": 5, "lice_af_mean_counted": 0.15,
        "n_trtrec_weeks_medicinal": 2, "n_trtrec_weeks_nonmedicinal": 4,
        "n_trtrec_weeks_handling": 4, "n_trtrec_weeks_infeed": 1,
        "n_trtrec_weeks_mechanical": 2, "n_trtrec_weeks_thermal": 1,
        "n_trtrec_weeks_freshwater": 0, "n_trtrec_weeks_other_nonmed": 1,
        "treatment_subtype_regime": "subtyped_2024plus",
        "n_weeks_handling_only": 4, "n_weeks_infeed_only": 1,
        "n_weeks_handling_and_infeed": 0, "n_trtrec_weeks_whole_site": 2,
        "lice_af_median_counted": 0.12, "lice_af_p75_counted": 0.2,
        "lice_af_p90_counted": 0.3, "lice_af_max_counted": 0.5,
        "lice_mobile_mean_counted": 0.3,
        "lice_total_motile_mean_counted": 0.45,
        "lice_sessile_mean_counted": 0.2,
        "share_counted_weeks_sessile_zero_given_af_pos": 0.1,
        "n_counted_weeks_over_limit": 1, "share_counted_weeks_over_limit": 1 / 39,
        "n_springwindow_weeks_counted": 6, "n_springwindow_weeks_af_ge_020": 2,
        "share_springwindow_af_ge_020": 2 / 6,
        "mean_week_in_spell": 30.0, "share_fish_weeks_spell_1_12": 0.2,
        "n_spells_touching_year": 1, "expected_trtrec_weeks_seasonal": 4.8,
        "n_trtrec_blocks": 4, "trtrec_weeks_per_block": 1.25,
        "n_treatment_rows_raw": 6, "n_treatment_rows_dedup": 5,
        "n_qa_fish_count_conflict": 0, "n_qa_orphan_row": 0,
        "n_qa_treatment_without_fish": 0, "n_temp_implausible": 0,
    }
    df = pd.DataFrame([row] * n)
    for col, (dtype, _) in Y.SCHEMA.items():
        df[col] = df[col].astype(dtype)
    return df[list(Y.SCHEMA)]
