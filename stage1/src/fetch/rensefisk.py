"""
Cleaner fish (rensefisk) stocked per locality -- Fiskeridirektoratet.

    https://register.fiskeridir.no/biomassestatistikk/BIOSTAT-LAKS-FLK/
        biostat-utsett02c-flk-rensefisk-lok.csv

Published as "Utsett av rensefisk 2019-2025 pr lokalitet (Fylke)". The
"(Fylke)" is the grouping of the publication page, not the unit of
observation -- the file itself is **locality x year x month x species**,
which is why an earlier audit wrongly concluded no locality-level
cleaner-fish data existed. See docs/REBUILD_DECISIONS.md, 2026-09-17.

Schema: AAR;MANED_KODE;MANED;FYLKE;LOKNR;ARTSID;UTSETT_STK
  UTSETT_STK = individuals released. Minimum 1, no zeros, no negatives:
  **absence of a row means no stocking, not a missing report.** Validated
  against the separate county-level stock series "Antall lokaliteter med
  rensefisk", where per-locality counts equal or slightly exceed the stock
  counts in every county-year, as they must.

The series is marked "Avsluttet" after 2025, which exactly spans the
analysis window.

Classification: **management variable / potential mediator, not an
exogenous site characteristic.** Deployment is decided at stocking on the
basis of expected lice pressure, so it sits on the path from site
characteristics through expected burden to observed burden. It is kept out
of the primary reduced-form adjustment set on those grounds -- not for lack
of data. Conditioning on it would block part of the effect RQ1 estimates
and, because it responds to *expected* burden which is unobserved, would
also open a collider path.

Species note: `Ikke spesifisert` is a legacy code carrying 32.5 of 60.9
million individuals in 2019 and absent from 2022, so the **species split is
only clean from 2022**. Totals are usable for the whole series.

Writes:
    data/raw/rensefisk_utsett_lokalitet.csv   response bytes, verbatim
    data/processed/rensefisk_site_year.csv    locality x year aggregate
"""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

from src.fetch._provenance import write_raw

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "rensefisk_utsett_lokalitet.csv"
OUT = ROOT / "data" / "processed" / "rensefisk_site_year.csv"

URL = ("https://register.fiskeridir.no/biomassestatistikk/BIOSTAT-LAKS-FLK/"
       "biostat-utsett02c-flk-rensefisk-lok.csv")
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}

# Analysis window, imported so it has exactly one definition.
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

SPECIES_CLEAN_FROM = 2022   # `Ikke spesifisert` disappears after 2021


def main() -> None:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    print(f"Fetching {URL}")
    r = requests.get(URL, headers=HEADERS, timeout=120)
    r.raise_for_status()

    df = pd.read_csv(io.BytesIO(r.content), sep=";", encoding="utf-8-sig")
    write_raw(RAW, r.content,
              source="Fiskeridirektoratet, Utsett av rensefisk pr lokalitet",
              url=URL, n_records=len(df), columns=list(df.columns),
              note="Locality x year x month x species. Absence of a row means "
                   "no stocking, not a missing report.")
    print(f"Wrote {RAW.relative_to(ROOT)} ({len(df)} rows, "
          f"{df['AAR'].min()}-{df['AAR'].max()})")

    df = df.rename(columns={"AAR": "iso_year", "LOKNR": "site_nr",
                            "ARTSID": "species", "UTSETT_STK": "n_stocked"})
    df["site_nr"] = df["site_nr"].astype("Int64")
    df["iso_year"] = df["iso_year"].astype("Int16")
    month_col = next(c for c in df.columns if c.startswith("M") and "KODE" in c)
    df["month"] = pd.to_numeric(df[month_col], errors="coerce").astype("Int8")

    w = df[df["iso_year"].between(FROM_YEAR, TO_YEAR)].copy()

    g = w.groupby(["site_nr", "iso_year"])
    out = pd.DataFrame({
        "rf_n_stocked": g["n_stocked"].sum(),
        "rf_months_stocked": g["month"].nunique(),
        "rf_n_species": g["species"].nunique(),
        "rf_species": g["species"].apply(lambda s: ";".join(sorted(set(s)))),
    }).reset_index()
    out["rf_stocked_any"] = True

    # Species-specific totals. Only interpretable from 2022; before that the
    # `Ikke spesifisert` code absorbs a large and varying share, so the split
    # is written as null rather than zero for earlier years.
    sp = (w.pivot_table(index=["site_nr", "iso_year"], columns="species",
                        values="n_stocked", aggfunc="sum")
            .rename(columns=lambda c: "rf_n_" + str(c).lower()
                    .replace(" ", "_").replace("ø", "o").replace("æ", "ae")
                    .replace("å", "a")))
    out = out.merge(sp.reset_index(), on=["site_nr", "iso_year"], how="left")
    pre = out["iso_year"] < SPECIES_CLEAN_FROM
    for c in [c for c in out.columns if c.startswith("rf_n_")
              and c not in ("rf_n_stocked", "rf_n_species")]:
        out.loc[pre, c] = pd.NA

    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(out)} locality-years, "
          f"{out['site_nr'].nunique()} localities)\n")

    # ---- coverage against the RQ1 population -----------------------------
    frame_path = ROOT / "data" / "processed" / "population_frame.csv"
    if frame_path.exists():
        frame = pd.read_csv(frame_path, encoding="utf-8-sig")
        pop = frame[frame["in_rq1_population"]]
        key = set(zip(pop["site_nr"].astype(int), pop["year"].astype(int)))
        have = set(zip(out["site_nr"].astype(int), out["iso_year"].astype(int)))
        print(f"RQ1 locality-years with stocking: {len(key & have)} of {len(key)} "
              f"({100 * len(key & have) / len(key):.1f}%)")
        print(f"RQ1 localities ever stocking:     "
              f"{len(set(out['site_nr'].astype(int)) & set(pop['site_nr'].astype(int)))} "
              f"of {pop['site_nr'].nunique()}")
        print("\nby year (share of that year's population):")
        for y in range(FROM_YEAR, TO_YEAR + 1):
            py = set(pop.loc[pop["year"] == y, "site_nr"].astype(int))
            hy = set(out.loc[out["iso_year"] == y, "site_nr"].astype(int))
            print(f"  {y}: {len(py & hy):>3} of {len(py)} "
                  f"({100 * len(py & hy) / len(py):.1f}%)")
        print("\nNOTE: the decline is a real industry trend, not missingness. "
              "National totals fall from 60.9M individuals in 2019 to 19.1M in 2025.")


if __name__ == "__main__":
    main()
