"""
Tests for treatment-week construction.

The audits established that BarentsWatch treatment rows are not events: 3745
rows across 2021-2025 are byte-identical duplicates of another row, with no date,
id or sequence column to separate them, and one locality-week carries 14 rows
that reduce to 2 distinct treatment descriptions. These tests pin the
deduplication behaviour so a future change cannot quietly reintroduce row counts
as a burden measure.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.build.site_week_panel import TREATMENT_KEY


TREATMENT_COLS = [
    "Uke", "År", "Lokalitetsnummer", "Lokalitetsnavn", "Tiltak", "Type behandling",
    "Virkestoff", "ArtsId", "Rensefisk", "Antall", "Omfang", "Kommunenummer",
    "Kommune", "Fylkesnummer", "Fylke", "Lat", "Lon", "ProduksjonsområdeId",
    "Produksjonsområde", "Antall merder",
]


def _row(**kw) -> dict:
    base = {c: None for c in TREATMENT_COLS}
    base.update({"Uke": "48", "År": "2025", "Lokalitetsnummer": "38857",
                 "Omfang": "deler av lokaliteten", "Antall merder": "1"})
    base.update(kw)
    return base


def _typed(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=TREATMENT_COLS).astype(object)
    df["site_nr"] = pd.to_numeric(df["Lokalitetsnummer"]).astype("Int64")
    df["iso_year"] = pd.to_numeric(df["År"]).astype("Int16")
    df["iso_week"] = pd.to_numeric(df["Uke"]).astype("Int8")
    return df


def _collapse(df: pd.DataFrame) -> pd.DataFrame:
    """The two documented deduplication steps."""
    return df.drop_duplicates().drop_duplicates(subset=TREATMENT_KEY)


def test_locality_38857_week48_reduces_from_14_rows_to_2():
    """The real worked example: 7 identical freshwater + 7 identical mechanical."""
    rows = (
        [_row(Tiltak="ikke-medikamentell", **{"Type behandling": "ferskvannsbehandling"})] * 7
        + [_row(Tiltak="ikke-medikamentell", **{"Type behandling": "mekanisk behandling"})] * 7
    )
    df = _typed(rows)
    assert len(df) == 14
    assert len(_collapse(df)) == 2


def test_a_treatment_week_is_one_week_regardless_of_row_count():
    rows = [_row(Tiltak="ikke-medikamentell",
                 **{"Type behandling": "mekanisk behandling"})] * 9
    collapsed = _collapse(_typed(rows))
    lok_weeks = collapsed.groupby(["site_nr", "iso_year", "iso_week"]).ngroups
    assert lok_weeks == 1


def test_distinct_descriptions_are_not_collapsed_together():
    """Deduplication must not merge genuinely different treatments."""
    rows = [
        _row(Tiltak="medikamentell", **{"Type behandling": "badebehandling"},
             Virkestoff="Azamethiphos"),
        _row(Tiltak="medikamentell", **{"Type behandling": "fôrbehandling"},
             Virkestoff="Emamectin benzoat"),
        _row(Tiltak="ikke-medikamentell", **{"Type behandling": "termisk behandling"}),
    ]
    assert len(_collapse(_typed(rows))) == 3


def test_omfang_distinguishes_rows():
    rows = [
        _row(Tiltak="ikke-medikamentell", **{"Type behandling": "mekanisk behandling"},
             Omfang="deler av lokaliteten"),
        _row(Tiltak="ikke-medikamentell", **{"Type behandling": "mekanisk behandling"},
             Omfang="hele lokaliteten"),
    ]
    assert len(_collapse(_typed(rows))) == 2


def test_row_count_and_week_count_diverge():
    """The failure mode this construction exists to prevent.

    A row-count burden measure reports 3x the treatment of a week-count measure
    on identical underlying activity.
    """
    one_row = _typed([_row(Tiltak="medikamentell",
                           **{"Type behandling": "badebehandling"})])
    three_dupes = _typed([_row(Tiltak="medikamentell",
                               **{"Type behandling": "badebehandling"})] * 3)
    assert len(one_row) != len(three_dupes)
    assert len(_collapse(one_row)) == len(_collapse(three_dupes)) == 1


@pytest.mark.parametrize("tiltak,expected_med", [
    ("medikamentell", True),
    ("ikke-medikamentell", False),
])
def test_medicinal_split_available_without_type_behandling(tiltak, expected_med):
    """`Tiltak` alone carries the primary split, so it works for 2021-2023 where
    `Type behandling` is empty for every non-medicinal row."""
    df = _typed([_row(Tiltak=tiltak, **{"Type behandling": None})])
    assert bool(df["Tiltak"].eq("medikamentell").any()) is expected_med
