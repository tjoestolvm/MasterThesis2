"""
Canonical site-week panel: one row per locality x ISO year x ISO week.

This is the intermediate unit MODEL_SPEC section 3.1 mandates. Site-year burden
outcomes are built from it in Phase 2; nothing here collapses time.

The grid is complete over *registered* weeks: for each locality in the population
frame, every ISO week of every year in which it was registered, left-joined onto
BarentsWatch. Bounding the grid by the registry dates is what makes
`bw_row_present` informative -- every cell is a week the locality could have
reported, so an absent row is a real reporting gap rather than an artefact of a
locality that did not exist yet.

Three states are kept separate and none of them is encoded as zero:

    bw_row_present   was there a source row at all
    fish_status      reported_fish_present / reported_probably_no_fish / no_report
    lice_counted     yes / no / no_report

`fish_status` is BarentsWatch's own `Trolig uten fisk` inference, not an
observation of stocking, and the column name says so. It is also not exogenous
exposure: a site under heavy burden may harvest early, shortening its fish-active
weeks and mechanically raising any per-week rate built on them. `fish_spell_id`
and `week_in_spell` are recorded so Phase 2 can test this rather than inherit it.

Treatment handling (approved 2026-09-17):
  1. deduplicate on the full row -- duplicates are byte-identical across all 20
     columns, so nothing distinguishes them and nothing is lost
  2. reduce to distinct (locality, year, week, Tiltak, Type behandling,
     Virkestoff, Omfang)
  3. a treatment week is a locality-week with at least one surviving row
  4. category flags are OR-aggregations, never counts
  5. no treatment events are constructed -- no date field is finer than week,
     Antall merder is unusable, and only 31.9% of treatment weeks are adjacent
     to the previous one

`treatment_recorded_week == False` means "no record in the BarentsWatch treatment
export", not "no treatment occurred". Raw and deduplicated row counts are carried
as diagnostics only and must never become outcomes: rows grow 102% across
2021-2025 while treatment weeks grow 22%, because the 2024 reporting change
inflated duplicate emission. That same change subtyped `Type behandling`, so
mechanical / thermal / freshwater are 2024-2025 variables and are null, not False,
before then. `treatment_subtype_regime` carries the regime so Phase 2 can
condition on it.

Writes:
    data/interim/site_week_panel.parquet        canonical panel
    data/processed/qa_site_week_coverage.csv    per-year / per-PO coverage
    data/processed/qa_site_week_columns.csv     per-column missingness
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.build import panel_schema as S
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"

FRAME = PROC / "population_frame.csv"
OUT = INTERIM / "site_week_panel.parquet"
OUT_CSV = INTERIM / "site_week_panel_preview.csv"
QA_COVERAGE = PROC / "qa_site_week_coverage.csv"
QA_COLUMNS = PROC / "qa_site_week_columns.csv"

TEMP_MAX_PLAUSIBLE = 25.0
TEMP_MIN_PLAUSIBLE = -2.0

TREATMENT_KEY = ["site_nr", "iso_year", "iso_week",
                 "Tiltak", "Type behandling", "Virkestoff", "Omfang"]


def iso_weeks_in_year(year: int) -> int:
    return date(year, 12, 28).isocalendar()[1]


# --------------------------------------------------------------------------
# raw readers
# --------------------------------------------------------------------------

def _read_raw(kind: str, year: int) -> pd.DataFrame:
    """Read one raw export with an explicit dtype contract.

    `Lusegrense uke` is read as string in every year. Left to inference it is
    object in 2021/2022/2025 and float64 in 2023/2024, because 38 rows carry the
    text "Ukjent"; concatenating those years silently mixes 0.5, 0.2 and a string.
    """
    path = RAW / f"barentswatch_{kind}_{year}.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} missing -- run python -m src.fetch.barentswatch first")
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=True)
    df.columns = [c.strip() for c in df.columns]
    return df


def _check_columns_stable(kind: str, years: range) -> list[str]:
    """H-invariant: the column set must be identical across years."""
    sets = {y: tuple(_read_raw(kind, y).columns) for y in years}
    first = sets[min(years)]
    for y, cols in sets.items():
        if cols != first:
            raise S.SchemaViolation(
                f"{kind}: column set differs in {y}.\n"
                f"  expected {first}\n  got      {cols}")
    return list(first)


def _to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype("Float64")


# --------------------------------------------------------------------------
# lice
# --------------------------------------------------------------------------

def load_lice(years: range) -> pd.DataFrame:
    _check_columns_stable("lice", years)
    parts = []
    for y in years:
        d = _read_raw("lice", y)
        parts.append(d)
    raw = pd.concat(parts, ignore_index=True)

    out = pd.DataFrame({
        "site_nr": pd.to_numeric(raw["Lokalitetsnummer"], errors="coerce").astype("Int64"),
        "iso_year": pd.to_numeric(raw["År"], errors="coerce").astype("Int16"),
        "iso_week": pd.to_numeric(raw["Uke"], errors="coerce").astype("Int8"),
        "locality_name": raw["Lokalitetsnavn"],
        "adult_female_lice": _to_num(raw["Voksne hunnlus"]),
        "mobile_lice": _to_num(raw["Lus i bevegelige stadier"]),
        "sessile_lice": _to_num(raw["Fastsittende lus"]),
        "sea_temp_c": _to_num(raw["Sjøtemperatur"]),
        "production_area_id": pd.to_numeric(
            raw["ProduksjonsområdeId"], errors="coerce").astype("Int8"),
    })

    # "Ukjent" -> null, deliberately and countably. Those 38 rows are exactly the
    # rows with no locality metadata at all, so they are marked as orphans rather
    # than treated as a threshold-parsing quirk.
    out["lice_limit_week"] = _to_num(raw["Lusegrense uke"])
    out["qa_orphan_row"] = raw["Lokalitetsnavn"].isna().astype("boolean")

    trolig = raw["Trolig uten fisk"].str.strip()
    telt = raw["Har telt lakselus"].str.strip()
    out["fish_status"] = np.where(trolig.eq("Ja"),
                                  "reported_probably_no_fish",
                                  "reported_fish_present")
    out["lice_counted"] = np.where(telt.eq("Ja"), "yes", "no")

    over = raw["Over lusegrense uke"].str.strip()
    # Source semantics: the flag uses >=, not >. Never recompute it -- 141 rows
    # are exact-equality cases and would flip.
    out["over_limit_reported"] = pd.Series(
        np.where(over.eq("Ja"), True, np.where(over.eq("Nei"), False, None)),
        index=out.index).astype("boolean")

    out["bw_row_present"] = True
    return out


# --------------------------------------------------------------------------
# treatments
# --------------------------------------------------------------------------

def load_treatments(years: range) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (locality-week treatment table, raw-row diagnostics)."""
    _check_columns_stable("treatments", years)
    raw = pd.concat([_read_raw("treatments", y) for y in years], ignore_index=True)

    raw["site_nr"] = pd.to_numeric(raw["Lokalitetsnummer"], errors="coerce").astype("Int64")
    raw["iso_year"] = pd.to_numeric(raw["År"], errors="coerce").astype("Int16")
    raw["iso_week"] = pd.to_numeric(raw["Uke"], errors="coerce").astype("Int8")

    key = ["site_nr", "iso_year", "iso_week"]
    n_raw = raw.groupby(key, dropna=True).size().rename("n_treatment_rows_raw")

    # Step 1: full-row deduplication. Duplicates are byte-identical on all 20
    # columns -- there is no date, id or sequence field that distinguishes them.
    dedup = raw.drop_duplicates()
    # Step 2: distinct treatment descriptions within the locality-week.
    dedup = dedup.drop_duplicates(subset=TREATMENT_KEY)
    n_dedup = dedup.groupby(key, dropna=True).size().rename("n_treatment_rows_dedup")

    tiltak = dedup["Tiltak"].str.strip()
    typ = dedup["Type behandling"].str.strip()
    dedup = dedup.assign(
        _med=tiltak.eq("medikamentell"),
        _nonmed=tiltak.eq("ikke-medikamentell"),
        _bath=typ.eq("badebehandling"),
        _feed=typ.eq("fôrbehandling"),
        _mech=typ.eq("mekanisk behandling"),
        _therm=typ.eq("termisk behandling"),
        _fresh=typ.eq("ferskvannsbehandling"),
        _other=typ.eq("annen behandling"),
        _whole=dedup["Omfang"].str.strip().eq("hele lokaliteten"),
    )

    # Step 4: OR-aggregate within the locality-week. Never a count.
    agg = dedup.groupby(key, dropna=True).agg(
        treatment_medicinal_week=("_med", "any"),
        treatment_nonmedicinal_week=("_nonmed", "any"),
        treatment_bath_week=("_bath", "any"),
        treatment_feed_week=("_feed", "any"),
        treatment_mechanical_week=("_mech", "any"),
        treatment_thermal_week=("_therm", "any"),
        treatment_freshwater_week=("_fresh", "any"),
        treatment_other_nonmed_week=("_other", "any"),
        treatment_whole_site=("_whole", "any"),
    )
    subs = (dedup.loc[dedup["Virkestoff"].notna()]
                 .groupby(key, dropna=True)["Virkestoff"]
                 .apply(lambda s: ";".join(sorted(set(s.str.strip()))))
                 .rename("active_substances"))

    tw = agg.join([n_raw, n_dedup, subs], how="left").reset_index()
    tw["treatment_recorded_week"] = True
    return tw, raw


# --------------------------------------------------------------------------
# grid
# --------------------------------------------------------------------------

def build_grid(frame: pd.DataFrame, years: range,
               observed: pd.DataFrame) -> pd.DataFrame:
    """Complete locality x ISO week grid.

    Covered: every locality-year in the RQ1 population, plus any registered
    locality-year BarentsWatch actually reports on. The second group is not part
    of the population but is retained so QA can see everything that reports --
    dropping it would hide exactly the localities whose exclusion should be
    auditable.
    """
    weeks = pd.DataFrame(
        [(y, w, iso_weeks_in_year(y))
         for y in years for w in range(1, iso_weeks_in_year(y) + 1)],
        columns=["iso_year", "iso_week", "weeks_in_iso_year"])

    reg = frame.loc[frame["registered_in_year"],
                    ["site_nr", "year", "in_rq1_population", "registry_status",
                     "has_nytek_certificate", "is_special_purpose",
                     "special_purpose_tokens", "placement_type"]].copy()
    reg = reg.rename(columns={"year": "iso_year"})

    seen = observed[["site_nr", "iso_year"]].drop_duplicates()
    seen["_observed"] = True
    reg = reg.merge(seen, on=["site_nr", "iso_year"], how="left")
    reg["_observed"] = reg["_observed"].fillna(False)
    reg = reg[reg["in_rq1_population"].fillna(False).astype(bool) | reg["_observed"]]
    reg = reg.drop(columns="_observed")

    return reg.merge(weeks, on="iso_year", how="left", validate="many_to_many")


# --------------------------------------------------------------------------
# assembly
# --------------------------------------------------------------------------

def _spells(df: pd.DataFrame) -> pd.DataFrame:
    """Consecutive-week runs of reported fish presence, per locality.

    Recorded so Phase 2 can examine whether the fish-active denominator is itself
    a response to burden (early harvest shortens it) rather than exogenous exposure.
    """
    df = df.sort_values(["site_nr", "iso_year", "iso_week"]).copy()
    present = df["fish_status"].eq("reported_fish_present")
    # A new spell starts at the first present week after a non-present week.
    new = present & ~present.groupby(df["site_nr"]).shift(1, fill_value=False)
    spell = new.groupby(df["site_nr"]).cumsum().where(present)
    df["fish_spell_id"] = spell.astype("Int32")
    df["week_in_spell"] = (
        df.groupby(["site_nr", "fish_spell_id"]).cumcount() + 1
    ).where(present).astype("Int16")
    return df


def build_panel(years: range) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    frame["site_nr"] = frame["site_nr"].astype("Int64")

    lice = load_lice(years)
    treat, treat_raw = load_treatments(years)

    grid = build_grid(frame, years, lice)

    # Localities observed in BarentsWatch but in neither registry layer cannot be
    # evaluated against registry criteria. They are carried with
    # registry_status "unresolved" so QA can see them, never silently dropped.
    known = set(frame["site_nr"].dropna().unique())
    unresolved = lice.loc[~lice["site_nr"].isin(known),
                          ["site_nr", "iso_year", "iso_week"]].drop_duplicates()
    if len(unresolved):
        unresolved = unresolved.assign(
            weeks_in_iso_year=unresolved["iso_year"].map(
                {y: iso_weeks_in_year(y) for y in years}).astype("Int8"),
            in_rq1_population=False,
            registry_status="unresolved",
            has_nytek_certificate=pd.NA,
            is_special_purpose=pd.NA,
            special_purpose_tokens=pd.NA,
            placement_type=pd.NA)
        grid = pd.concat([grid, unresolved], ignore_index=True)

    grid = grid.drop_duplicates(["site_nr", "iso_year", "iso_week"])

    panel = grid.merge(lice, on=["site_nr", "iso_year", "iso_week"],
                       how="left", validate="one_to_one")
    panel = panel.merge(treat, on=["site_nr", "iso_year", "iso_week"],
                        how="left", validate="one_to_one")

    # --- presence semantics ------------------------------------------------
    panel["bw_row_present"] = panel["bw_row_present"].fillna(False).astype("boolean")
    absent = ~panel["bw_row_present"].astype(bool)
    panel.loc[absent, "fish_status"] = "no_report"
    panel.loc[absent, "lice_counted"] = "no_report"
    panel["fish_status"] = panel["fish_status"].astype("string")
    panel["lice_counted"] = panel["lice_counted"].astype("string")
    panel["qa_orphan_row"] = panel["qa_orphan_row"].fillna(False).astype("boolean")

    # --- treatment semantics ----------------------------------------------
    # False here means "no record", not "no treatment". See TREATMENT_SEMANTICS.
    for col in ("treatment_recorded_week", "treatment_medicinal_week",
                "treatment_nonmedicinal_week", "treatment_bath_week",
                "treatment_feed_week"):
        panel[col] = panel[col].fillna(False).astype("boolean")

    # Subtyped categories exist only from 2024. Before that they are null, so a
    # Phase 2 rate cannot silently read an unsubtyped year as zero mechanical use.
    pre = panel["iso_year"] < S.SUBTYPE_FIRST_YEAR
    for col in ("treatment_mechanical_week", "treatment_thermal_week",
                "treatment_freshwater_week", "treatment_other_nonmed_week"):
        panel[col] = panel[col].astype("boolean")
        panel.loc[~pre, col] = panel.loc[~pre, col].fillna(False)
        panel.loc[pre, col] = pd.NA
    panel["treatment_subtype_regime"] = np.where(
        pre, "unsubtyped_pre2024", "subtyped_2024plus")
    panel["treatment_subtype_regime"] = panel["treatment_subtype_regime"].astype("string")
    panel["treatment_whole_site"] = panel["treatment_whole_site"].astype("boolean")
    panel["active_substances"] = panel["active_substances"].astype("string")

    # --- mutually exclusive week classification ----------------------------
    # Diagnostic, for economic bookkeeping. The burden flags stay non-exclusive.
    _h = (panel["treatment_bath_week"].fillna(False).astype(bool)
          | panel["treatment_nonmedicinal_week"].fillna(False).astype(bool))
    _f = panel["treatment_feed_week"].fillna(False).astype(bool)
    _t = panel["treatment_recorded_week"].fillna(False).astype(bool)
    panel["treatment_week_class"] = pd.Series(np.select(
        [~_t, _h & _f, _h & ~_f, ~_h & _f],
        ["no_treatment_record", "handling_and_infeed", "handling_only", "infeed_only"],
        default="unresolved"), index=panel.index).astype("string")

    # --- temperature QA ----------------------------------------------------
    t = panel["sea_temp_c"]
    # np.select rejects pandas nullable booleans, so each condition is taken to a
    # plain numpy bool array with NA treated as False.
    def _cond(mask) -> np.ndarray:
        return mask.fillna(False).to_numpy(dtype=bool)

    panel["sea_temp_flag"] = pd.Series(np.select(
        [_cond(t.isna()), _cond(t.gt(TEMP_MAX_PLAUSIBLE)),
         _cond(t.lt(TEMP_MIN_PLAUSIBLE)), _cond(t.eq(0.0))],
        ["missing", "implausible_high", "implausible_low", "zero"],
        default="ok"), index=panel.index).astype("string")

    # --- QA markers --------------------------------------------------------
    panel["qa_fish_count_conflict"] = (
        panel["fish_status"].eq("reported_probably_no_fish")
        & panel["lice_counted"].eq("yes")).astype("boolean")
    panel["qa_treatment_without_fish"] = (
        panel["treatment_recorded_week"].astype(bool)
        & ~panel["fish_status"].eq("reported_fish_present")).astype("boolean")

    panel = _spells(panel)

    # --- final typing ------------------------------------------------------
    # Merges upcast Int16/Int8 keys to Int64; restore the declared dtypes.
    panel["site_nr"] = panel["site_nr"].astype("Int64")
    panel["iso_year"] = panel["iso_year"].astype("Int16")
    panel["iso_week"] = panel["iso_week"].astype("Int8")
    panel["weeks_in_iso_year"] = panel["weeks_in_iso_year"].astype("Int8")
    panel["production_area_id"] = panel["production_area_id"].astype("Int8")
    panel["in_rq1_population"] = panel["in_rq1_population"].fillna(False).astype("boolean")
    panel["registry_status"] = panel["registry_status"].astype("string")
    for c in ("has_nytek_certificate", "is_special_purpose"):
        panel[c] = panel[c].astype("boolean")
    for c in ("special_purpose_tokens", "placement_type"):
        panel[c] = panel[c].astype("string")
    for c in ("n_treatment_rows_raw", "n_treatment_rows_dedup"):
        panel[c] = panel[c].astype("Int32")

    panel = panel[list(S.SCHEMA)].sort_values(
        ["site_nr", "iso_year", "iso_week"]).reset_index(drop=True)
    return panel, treat_raw


# --------------------------------------------------------------------------
# QA tables
# --------------------------------------------------------------------------

def coverage_table(panel: pd.DataFrame) -> pd.DataFrame:
    p = panel[panel["in_rq1_population"].astype(bool)]
    g = p.groupby("iso_year")
    qa = pd.DataFrame({
        "n_localities_in_frame": g["site_nr"].nunique(),
        "n_weeks_expected": g.size(),
        "n_weeks_with_row": g["bw_row_present"].apply(lambda s: int(s.sum())),
        "n_weeks_fish_present": g["fish_status"].apply(
            lambda s: int(s.eq("reported_fish_present").sum())),
        "n_weeks_counted": g["lice_counted"].apply(lambda s: int(s.eq("yes").sum())),
        "n_weeks_fish_present_not_counted": g.apply(
            lambda d: int((d["fish_status"].eq("reported_fish_present")
                           & d["lice_counted"].eq("no")).sum()), include_groups=False),
        "n_treatment_weeks": g["treatment_recorded_week"].apply(lambda s: int(s.sum())),
        "n_treatment_weeks_medicinal": g["treatment_medicinal_week"].apply(
            lambda s: int(s.sum())),
        "n_treatment_weeks_nonmedicinal": g["treatment_nonmedicinal_week"].apply(
            lambda s: int(s.sum())),
        "n_treatment_rows_raw": g["n_treatment_rows_raw"].sum(),
        "n_treatment_rows_dedup": g["n_treatment_rows_dedup"].sum(),
        "max_treatment_rows_in_a_week": g["n_treatment_rows_raw"].max(),
        "n_orphan_rows": g["qa_orphan_row"].apply(lambda s: int(s.sum())),
        "n_fish_count_conflicts": g["qa_fish_count_conflict"].apply(lambda s: int(s.sum())),
        "n_treatment_without_fish": g["qa_treatment_without_fish"].apply(
            lambda s: int(s.sum())),
        "n_temp_implausible": g["sea_temp_flag"].apply(
            lambda s: int(s.isin(["implausible_high", "implausible_low"]).sum())),
        "n_with_nytek": g["has_nytek_certificate"].apply(lambda s: int(s.fillna(False).sum())),
    }).reset_index()
    qa["pct_grid_filled"] = (100 * qa["n_weeks_with_row"] / qa["n_weeks_expected"]).round(2)
    qa["pct_fish_weeks_counted"] = (
        100 * qa["n_weeks_counted"] / qa["n_weeks_fish_present"]).round(2)
    return qa


def column_table(panel: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "column": list(panel.columns),
        "dtype": [str(panel[c].dtype) for c in panel.columns],
        "n_null": [int(panel[c].isna().sum()) for c in panel.columns],
        "pct_null": [round(100 * panel[c].isna().mean(), 2) for c in panel.columns],
        "n_unique": [int(panel[c].nunique(dropna=True)) for c in panel.columns],
    })


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-only", action="store_true",
                    help="validate an existing panel without rewriting it")
    args = ap.parse_args()
    years = range(FROM_YEAR, TO_YEAR + 1)

    if args.check_only:
        if not OUT.exists():
            raise FileNotFoundError(f"{OUT} does not exist -- build it first")
        panel = pd.read_parquet(OUT)
    else:
        panel, _ = build_panel(years)

    print(f"Panel: {len(panel):,} rows, {panel['site_nr'].nunique():,} localities, "
          f"{FROM_YEAR}-{TO_YEAR}")

    warnings = S.validate(panel)
    print("\nHard invariants: PASS")
    if warnings:
        print("Soft checks (reported, not fatal):")
        for w in warnings:
            print(f"  {w}")

    if not args.check_only:
        INTERIM.mkdir(parents=True, exist_ok=True)
        panel.to_parquet(OUT, index=False)
        panel.head(2000).to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
        print(f"\nWrote {OUT.relative_to(ROOT)}")

        cov = coverage_table(panel)
        cov.to_csv(QA_COVERAGE, index=False, encoding="utf-8-sig")
        column_table(panel).to_csv(QA_COLUMNS, index=False, encoding="utf-8-sig")
        print(f"Wrote {QA_COVERAGE.relative_to(ROOT)}")
        print(f"Wrote {QA_COLUMNS.relative_to(ROOT)}\n")
        with pd.option_context("display.width", 200, "display.max_columns", 50):
            print(cov.to_string(index=False))


if __name__ == "__main__":
    main()
