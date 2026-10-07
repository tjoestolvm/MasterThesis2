"""
RQ1 target population frame: one row per locality x year.

The frame answers "which localities were, in year Y, marine commercial Atlantic
salmon grow-out localities?" and nothing else. It is defined **solely** from the
registry state. BarentsWatch fish presence and reporting behaviour must not enter
the definition: reporting is downstream of burden, so conditioning the population
on it would select on a variable determined by the outcome. Eligibility for a
particular RQ1 outcome (counted weeks, fish-active weeks) is a property of the
*analytical sample*, constructed later from the panel.

Inclusion rule, approved 2026-09-17 (docs/REBUILD_DECISIONS.md):

    marine          plassering in (SJØ, HAV) and vannmiljo in (SALTVANN, SALT)
                    `placement_type` is carried through so the single HAV
                    (offshore) locality can be excluded in robustness checks
    commercial      til_formaal contains KOMMERSIELL
    grow-out        til_produksjonsform contains Matfisk
    not a harvest cage   til_formaal does not contain SLAKTEMERD
    salmon          til_arter contains Laks   (a PERMIT field -- see below)
    registered in Y klareringsdato <= year end, and
                    trukket_dato is null or >= year start

`permitted_for_salmon` is deliberately not called `is_salmon`. `til_arter` records
what a locality is permitted to hold, not what was in the water in a given week;
1220 of 1782 active rows read "Laks, Regnbueørret, Ørret". No public source
resolves this, and the limitation belongs in the thesis rather than in a column
name that overstates it.

Special-purpose sites (FORSKNING, VISNING, UNDERVISNING or UTVIKLING alongside
KOMMERSIELL) are kept and flagged `is_special_purpose` so RQ1 can run a
sensitivity analysis excluding them. The token set is explicit: a substring test
for VISNING also matches UNDERVISNING.

Localities are drawn from BOTH registry layers. Using only the active layer would
impose survivorship selection -- 89 localities that appear in BarentsWatch
2021-2025 are absent from it, and closure is plausibly correlated with burden.
Localities resolved in the withdrawn layer are evaluated against the same criteria
for the relevant year, so a locality withdrawn in 2024 is *inside* the population
for 2021-2023. A locality observed in BarentsWatch but present in neither layer
cannot be evaluated against registry criteria at all; it is marked
`registry_status = "unresolved"` by the panel builder and reported in QA rather
than silently dropped.

`til_innehavere` (licence holder) is carried for descriptive and robustness use
only. It is a 2026 snapshot, it is a multi-valued name string rather than an
organisation number ("EIDESVIK LAKS AS, LINGALAKS AS, ..."), and 184 of 320
holders own a single locality, so it is collinear with the site. It must not be
used as a primary fixed effect or as the primary clustering dimension; primary
clustering remains the locality. Approved 2026-09-17.

Writes:
    data/processed/population_frame.csv      locality x year, one row per pair
    data/processed/population_frame_qa.csv   per-year counts and exclusion reasons
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

ACTIVE = PROC / "akvakultur_lokaliteter.csv"
DELETED = PROC / "akvakultur_slettede.csv"
NYTEK_SITES = PROC / "nytek_sites.csv"
OUT = PROC / "population_frame.csv"
OUT_QA = PROC / "population_frame_qa.csv"

# Must match src/fetch/barentswatch.py. Imported rather than redeclared so the
# analysis window has exactly one definition.
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

CRITERIA = ["is_sea", "is_commercial", "is_matfisk",
            "not_slaktemerd", "permitted_for_salmon"]


def load_registry() -> pd.DataFrame:
    """Both layers, stacked, with one vocabulary."""
    if not ACTIVE.exists() or not DELETED.exists():
        raise FileNotFoundError(
            f"{ACTIVE.name} / {DELETED.name} missing -- run "
            "python -m src.fetch.akvakulturregisteret first"
        )
    keep = ["site_nr", "navn", "registry_status", "plassering", "vannmiljo",
            "til_formaal", "til_arter", "til_produksjonsform", "kapasitet_lok",
            "fylke", "kommune", "klareringsdato", "trukket_dato",
            "is_sea", "is_commercial", "permitted_for_salmon", "is_matfisk",
            "is_slaktemerd", "is_special_purpose", "special_purpose_tokens",
            "til_innehavere", "lat", "lon"]

    frames = []
    for path in (ACTIVE, DELETED):
        df = pd.read_csv(path, encoding="utf-8-sig")
        for c in keep:
            if c not in df.columns:
                df[c] = pd.NA
        # tempcapacity / capacity_reduced matter because kapasitet_lok is a 2026
        # snapshot and capacity is adjusted downward under the traffic-light
        # regime -- a site whose capacity was cut for lice reasons otherwise
        # carries the reduced figure retroactively across 2021-2025.
        df = df[keep + [c for c in ("tempcapacity", "capacity_reduced",
                                    "prodareacode", "klareringstype")
                        if c in df.columns]]
        frames.append(df)
    reg = pd.concat(frames, ignore_index=True)

    for c in ("klareringsdato", "trukket_dato"):
        reg[c] = pd.to_datetime(reg[c], errors="coerce")
    reg["site_nr"] = reg["site_nr"].astype("Int64")
    # Explicit name so downstream robustness checks can exclude the single HAV
    # (offshore) locality without reasoning about a Norwegian column name.
    reg["placement_type"] = reg["plassering"]

    # Audited 2026-09-17: NO site_nr appears in both layers, and neither layer
    # has internal duplicates (4269 stacked rows, 0 duplicated site_nr). Each
    # locality number therefore carries exactly one clearance and at most one
    # withdrawal -- one registration spell, never several.
    #
    # Re-registration does happen, but under a NEW site_nr: 254 name-matched
    # pairs across the layers have different numbers (40 withdrawn 2019 or
    # later), e.g. SVARTBERGET 10798 withdrawn 2019-03-22 and 45000 cleared
    # 2020-03-05. Those are correctly treated as separate localities here,
    # because BarentsWatch, NYTEK and the register all key on site_nr -- a
    # re-registered site is a new record in every source the thesis joins.
    # Name matching would not be safe evidence anyway: BREIVIKA, STRAUMEN and
    # LANGHOLMEN each match several active localities.
    #
    # Assert rather than silently deduplicate. If a future registry vintage does
    # produce an overlapping site_nr, that is a real change in the source and it
    # must stop the build, not be resolved by an undocumented precedence rule.
    dup = reg.loc[reg["site_nr"].duplicated(keep=False), "site_nr"]
    if len(dup):
        raise AssertionError(
            f"{dup.nunique()} site_nr appear more than once across registry layers "
            f"(e.g. {sorted(dup.unique())[:5]}). This did not occur in the 2026-09-17 "
            "vintage. A locality with several registration spells needs interval "
            "handling in build_frame(), not deduplication here."
        )
    return reg


def build_frame(reg: pd.DataFrame, years: range) -> pd.DataFrame:
    reg = reg.copy()
    reg["not_slaktemerd"] = ~reg["is_slaktemerd"].fillna(False).astype(bool)
    for c in CRITERIA:
        reg[c] = reg[c].fillna(False).astype(bool)

    rows = []
    for year in years:
        y_start = pd.Timestamp(year, 1, 1)
        y_end = pd.Timestamp(year, 12, 31)
        d = reg.copy()
        d["year"] = year
        # Registered at any point during the year. A null klareringsdato cannot
        # be assumed registered -- it is recorded as a failure with its own
        # exclusion reason rather than silently passing or failing the test.
        d["cleared_by_year_end"] = d["klareringsdato"].notna() & (d["klareringsdato"] <= y_end)
        d["not_withdrawn_before_year"] = d["trukket_dato"].isna() | (d["trukket_dato"] >= y_start)
        d["registered_in_year"] = d["cleared_by_year_end"] & d["not_withdrawn_before_year"]
        d["in_rq1_population"] = d[CRITERIA].all(axis=1) & d["registered_in_year"]
        rows.append(d)

    frame = pd.concat(rows, ignore_index=True)

    # First failing criterion, for the QA table. Order is the order in CRITERIA.
    def reason(r: pd.Series) -> str:
        if r["in_rq1_population"]:
            return "included"
        for c in CRITERIA:
            if not r[c]:
                # `not_slaktemerd` failing means the locality IS a harvest cage;
                # report it that way rather than as a double negative.
                return "is_slaktemerd" if c == "not_slaktemerd" else f"not_{c}"
        if not r["cleared_by_year_end"]:
            return "not_cleared_by_year_end"
        if not r["not_withdrawn_before_year"]:
            return "withdrawn_before_year"
        return "unknown"

    frame["exclusion_reason"] = frame.apply(reason, axis=1)

    if NYTEK_SITES.exists():
        nytek = set(pd.read_csv(NYTEK_SITES, encoding="utf-8-sig")["site_nr"])
        frame["has_nytek_certificate"] = frame["site_nr"].isin(nytek)
    else:
        frame["has_nytek_certificate"] = pd.NA

    return frame.sort_values(["year", "site_nr"]).reset_index(drop=True)


def main() -> None:
    years = range(FROM_YEAR, TO_YEAR + 1)
    reg = load_registry()
    print(f"Registry: {len(reg)} localities "
          f"({(reg['registry_status'] == 'active').sum()} active, "
          f"{(reg['registry_status'] == 'withdrawn').sum()} withdrawn)")

    frame = build_frame(reg, years)
    frame.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(frame)} locality-year rows)\n")

    inc = frame[frame["in_rq1_population"]]
    qa = (inc.groupby("year")
             .agg(n_localities=("site_nr", "nunique"),
                  n_from_active_layer=("registry_status",
                                       lambda s: int((s == "active").sum())),
                  n_from_withdrawn_layer=("registry_status",
                                          lambda s: int((s == "withdrawn").sum())),
                  n_with_nytek=("has_nytek_certificate", "sum"),
                  n_special_purpose=("is_special_purpose",
                                      lambda s: int(s.fillna(False).sum())),
                  mtb_median=("kapasitet_lok", "median"))
             .reset_index())
    qa["pct_with_nytek"] = (100 * qa["n_with_nytek"] / qa["n_localities"]).round(1)
    qa.to_csv(OUT_QA, index=False, encoding="utf-8-sig")
    print("RQ1 population by year:")
    print(qa.to_string(index=False))

    print("\nExclusion reasons (first failing criterion), all locality-years:")
    print(frame["exclusion_reason"].value_counts().to_string())

    print(f"\nDistinct localities ever in the population {FROM_YEAR}-{TO_YEAR}: "
          f"{inc['site_nr'].nunique()}")
    print(f"Wrote {OUT_QA.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
