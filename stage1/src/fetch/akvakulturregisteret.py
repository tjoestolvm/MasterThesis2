"""
Akvakulturregisteret -- locality register: MTB (maximum allowed biomass),
species, purpose, permit holders, and clearance / withdrawal dates. Fills the
gap NYTEK23 doesn't cover at all: NYTEK has site conditions and equipment,
nothing about permitted biomass or who holds the permit.

Two layers are fetched, because one is not enough to build a population frame:

    layer 0  Lokaliteter            currently-active localities
    layer 1  Slettete lokaliteter   withdrawn localities, with trukket_dato

Layer 0 alone is a *snapshot*, not a register. `status_lokalitet` is "AKTIV" for
every row it returns, so the old `is_active` flag was tautological and concealed
the absence of any time dimension. Building an RQ1 population frame from layer 0
alone imposes survivorship selection: 89 localities present in BarentsWatch
2021-2025 are absent from it, 33 of them with real fish-active weeks. 83 of those
89 resolve against layer 1. See docs/REBUILD_DECISIONS.md, 2026-09-17.

`klareringsdato` (both layers) and `trukket_dato` (layer 1) are what make a
locality-year population frame possible -- they are consumed by
src/build/population_frame.py, which is where inclusion rules live. This module
fetches and flags; it does not define the population.

Endpoint: https://gis.fiskeridir.no/server/rest/services/Yggdrasil/
          Akvakulturregisteret/MapServer
~1782 active and 2487 withdrawn localities (2026-09-17), both under the 2000-row
page limit for a single query on layer 0; layer 1 is paged.

Join key: `loknr` -- confirmed the same locality number as NYTEK's `site_nr` and
BarentsWatch's `Lokalitetsnummer` (cross-checked against site 10029 in all three
sources, 2026-08-20).

Known structure, not a bug: a locality can have multiple companies and multiple
tillatelser attached (e.g. site 10029 has 4 companies, 11 permits) -- MTB at
`kapasitet_lok` is a locality-level cap, not cleanly divisible by company from
this table alone.

`kapasitet_lok` (klarert kapasitet) vs `tempcapacity` (gjeldende kapasitet) can
differ -- e.g. a temporary reduction or dispensation. Both are kept;
`capacity_reduced` flags where they don't match rather than picking one.

Writes:
    data/raw/akvakulturregisteret.geojson          layer 0, raw bytes
    data/raw/akvakulturregisteret_slettede.json    layer 1, raw bytes
    data/processed/akvakultur_lokaliteter.csv      active localities, flags added
    data/processed/akvakultur_slettede.csv         withdrawn localities
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

from src.fetch._provenance import write_raw

ROOT = Path(__file__).resolve().parents[2]
RAW_ACTIVE = ROOT / "data" / "raw" / "akvakulturregisteret.geojson"
RAW_DELETED = ROOT / "data" / "raw" / "akvakulturregisteret_slettede.json"
NYTEK_SITES = ROOT / "data" / "processed" / "nytek_sites.csv"
OUT_ACTIVE = ROOT / "data" / "processed" / "akvakultur_lokaliteter.csv"
OUT_DELETED = ROOT / "data" / "processed" / "akvakultur_slettede.csv"

BASE = ("https://gis.fiskeridir.no/server/rest/services/Yggdrasil/"
        "Akvakulturregisteret/MapServer")
LAYER_ACTIVE = 0
LAYER_DELETED = 1
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}

# klareringsdato / klareringstype were not requested before 2026-09-17. Without
# them the frame has no time dimension at all.
FIELDS_ACTIVE = [
    "loknr", "navn", "status_lokalitet", "plassering", "vannmiljo",
    "til_formaal", "til_arter", "til_produksjonsform",
    "kapasitet_lok", "tempcapacity", "kapasitet_unittype",
    "til_innehavere", "til_tillatelser", "prodareacode",
    "fylke", "kommune", "lat", "lon",
    "klareringsdato", "klareringstype",
]

# Layer 1 uses different field names for the same concepts (`arter_siste`
# rather than `til_arter`, and so on). They are renamed to the layer-0 spelling
# in `_normalise_deleted` so the population frame sees one vocabulary.
FIELDS_DELETED = [
    "loknr", "loknavn", "status_lokalitet", "plassering", "vannmiljø",
    "formaal_siste", "arter_siste", "produksjonsform_siste",
    "kapasitet_lok", "innehaver_siste", "tillatelser_siste",
    "fylkesnavn", "kommunenavn",
    "klareringsdato", "trukket_dato",
]

PAGE_SIZE = 1000


def _query(layer: int, fields: list[str], out_format: str) -> dict:
    """Page through an ArcGIS layer. Returns a geojson/json dict with all features."""
    features: list[dict] = []
    offset = 0
    while True:
        params = {
            "where": "1=1",
            "outFields": ",".join(fields),
            "f": out_format,
            "resultOffset": offset,
            "resultRecordCount": PAGE_SIZE,
            # Always request geometry. Layer 1 is esriGeometryPoint and carries
            # real coordinates; discarding them left 48 withdrawn localities with
            # no lat/lon, which broke every distance-based predictor for exactly
            # the sites the historical layer exists to recover.
            "returnGeometry": "true",
        }
        r = requests.get(f"{BASE}/{layer}/query", params=params,
                         headers=HEADERS, timeout=120)
        r.raise_for_status()
        page = r.json()
        key = "features"
        got = page.get(key, [])
        features.extend(got)
        if len(got) < PAGE_SIZE:
            page[key] = features
            return page
        offset += PAGE_SIZE


def _props(payload: dict) -> list[dict]:
    """Feature properties plus point coordinates, from geojson or esri json."""
    out = []
    for f in payload.get("features", []):
        rec = dict(f.get("properties") or f.get("attributes") or {})
        geom = f.get("geometry") or {}
        if geom.get("type") == "Point" and geom.get("coordinates"):
            lon, lat = geom["coordinates"][:2]
            rec.setdefault("lon", lon)
            rec.setdefault("lat", lat)
        elif "x" in geom and "y" in geom:
            rec.setdefault("lon", geom["x"])
            rec.setdefault("lat", geom["y"])
        out.append(rec)
    return out


def _epoch_ms_to_date(s: pd.Series) -> pd.Series:
    """ArcGIS date fields come back as epoch milliseconds, or as ISO text in geojson.

    Epoch values encode Norwegian local midnight, so a naive UTC conversion lands
    them at 22:00 or 23:00 on the *previous* day. That would misassign any
    1 January clearance to the previous year, which matters because the population
    frame is built by year. Convert through Europe/Oslo and keep the date only.
    """
    if pd.api.types.is_numeric_dtype(s):
        dt = pd.to_datetime(s, unit="ms", errors="coerce", utc=True)
        return dt.dt.tz_convert("Europe/Oslo").dt.tz_localize(None).dt.normalize()
    dt = pd.to_datetime(s, errors="coerce", format="mixed", utc=True)
    return dt.dt.tz_convert("Europe/Oslo").dt.tz_localize(None).dt.normalize()


def _normalise_deleted(df: pd.DataFrame) -> pd.DataFrame:
    """Rename layer-1 fields to the layer-0 vocabulary."""
    return df.rename(columns={
        "loknr": "site_nr",
        "loknavn": "navn",
        "vannmiljø": "vannmiljo",
        "formaal_siste": "til_formaal",
        "arter_siste": "til_arter",
        "produksjonsform_siste": "til_produksjonsform",
        "innehaver_siste": "til_innehavere",
        "tillatelser_siste": "til_tillatelser",
        "fylkesnavn": "fylke",
        "kommunenavn": "kommune",
    })


def harmonise_fylke(s: pd.Series) -> pd.Series:
    """One vocabulary for county names across both layers.

    Layer 0 writes "NORDLAND"; layer 1 writes the multilingual official form
    "Nordland - Nordlannda - Nordlanda - Nordlaante". Concatenating the layers
    unharmonised produced 15 distinct strings for 8 counties, splitting the 48
    withdrawn-layer localities into phantom counties -- and those are exactly the
    localities with no NYTEK coverage, so the phantom counties looked
    systematically different.
    """
    return (s.astype("string").str.split(" - ").str[0]
             .str.strip().str.upper())


def _add_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Descriptive flags only. Population inclusion lives in src/build/population_frame.py.

    Flag, don't drop -- same principle as technology_flags.py. Anyone narrowing
    to a particular population downstream applies these explicitly instead of
    inheriting a silent filter.
    """
    # Layer 0 and layer 1 use different vocabularies for the same concept:
    # layer 0 says vannmiljo "SALTVANN", layer 1 says "SALT". Accept both, or
    # every withdrawn locality silently fails the marine test.
    # `HAV` is offshore and is marine by any reading; there is 1 such locality.
    df["is_sea"] = (
        df["plassering"].isin(["SJØ", "HAV"])
        & df["vannmiljo"].isin(["SALTVANN", "SALT"])
    )
    # `til_formaal` is often a combined field ("KOMMERSIELL, VISNING",
    # "FORSKNING, KOMMERSIELL"), so exact equality against "KOMMERSIELL"
    # undercounts real commercial sites -- caught 2026-08-24: 151 real sea-based
    # matfisk/laks sites were flagged non-commercial this way, disproportionately
    # among alternative-technology pilot sites. See docs/02_beslutningslogg.md.
    df["is_commercial"] = df["til_formaal"].str.contains("KOMMERSIELL", na=False)
    # `til_arter` is a PERMIT field. It records what the locality is permitted to
    # hold, not what was in the water in a given week -- hence the name. No public
    # source supports `is_salmon`.
    df["permitted_for_salmon"] = df["til_arter"].str.contains("Laks", na=False)
    df["is_matfisk"] = df["til_produksjonsform"].str.contains("Matfisk", na=False)
    # Harvest cages report lice but are not grow-out production. Excluded from the
    # RQ1 population explicitly rather than incidentally via the KOMMERSIELL test.
    df["is_slaktemerd"] = df["til_formaal"].fillna("").apply(
        lambda v: "SLAKTEMERD" in {t.strip().upper() for t in v.split(",")})
    # Kept in the population but flagged, so RQ1 can run a robustness
    # specification excluding them (approved 2026-09-17).
    #
    # Defined as the COMPLEMENT of pure commercial production rather than as an
    # enumerated list of special purposes. An enumerated list missed MANNTALL,
    # FISKEPARK and FANGSTBASERT on the first pass, and would miss any token a
    # future registry vintage introduces. Token-exact, not substring: a plain
    # `VISNING` substring test also matches UNDERVISNING, which silently swept
    # 48 teaching sites in as "display" sites.
    #
    # Observed vocabulary across both layers (2026-09-17): KOMMERSIELL,
    # FORSKNING, VISNING, UNDERVISNING, SLAKTEMERD, MANNTALL, FISKEPARK,
    # UTVIKLING, FANGSTBASERT. SLAKTEMERD is a production role, not a special
    # purpose, and carries its own flag and its own exclusion.
    _NOT_SPECIAL = {"KOMMERSIELL", "SLAKTEMERD"}

    def _tokens(v: str) -> set[str]:
        return {t.strip().upper() for t in v.split(",") if t.strip()}

    df["is_special_purpose"] = df["til_formaal"].fillna("").apply(
        lambda v: bool(_tokens(v) - _NOT_SPECIAL))
    # The actual tokens, so a Phase 2 robustness spec can exclude selectively
    # (e.g. FORSKNING only) rather than all-or-nothing.
    df["special_purpose_tokens"] = df["til_formaal"].fillna("").apply(
        lambda v: ";".join(sorted(_tokens(v) - _NOT_SPECIAL)) or None)
    if "tempcapacity" in df.columns:
        df["capacity_reduced"] = (
            df["tempcapacity"].notna() & df["kapasitet_lok"].notna()
            & (df["tempcapacity"] < df["kapasitet_lok"])
        )
    return df


def main() -> None:
    RAW_ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    OUT_ACTIVE.parent.mkdir(parents=True, exist_ok=True)

    # ---- layer 0: active localities -------------------------------------
    print("Fetching Akvakulturregisteret layer 0 (Lokaliteter)...")
    payload = _query(LAYER_ACTIVE, FIELDS_ACTIVE, "geojson")
    if not payload.get("features"):
        raise RuntimeError("Layer 0 returned no features -- endpoint shape may have changed")
    content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    write_raw(RAW_ACTIVE, content,
              source="Fiskeridirektoratet Yggdrasil Akvakulturregisteret layer 0",
              url=f"{BASE}/{LAYER_ACTIVE}/query",
              params={"where": "1=1", "outFields": ",".join(FIELDS_ACTIVE)},
              n_records=len(payload["features"]), columns=FIELDS_ACTIVE)
    print(f"Wrote {RAW_ACTIVE.relative_to(ROOT)} ({len(payload['features'])} localities)")

    active = pd.DataFrame(_props(payload)).rename(columns={"loknr": "site_nr"})
    active["klareringsdato"] = _epoch_ms_to_date(active["klareringsdato"])
    active["registry_status"] = "active"
    active["fylke"] = harmonise_fylke(active["fylke"])
    active["trukket_dato"] = pd.NaT
    active = _add_flags(active).sort_values("site_nr")
    active.to_csv(OUT_ACTIVE, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT_ACTIVE.relative_to(ROOT)} ({len(active)} rows)")

    # ---- layer 1: withdrawn localities ----------------------------------
    print("\nFetching Akvakulturregisteret layer 1 (Slettete lokaliteter)...")
    payload_d = _query(LAYER_DELETED, FIELDS_DELETED, "geojson")
    if not payload_d.get("features"):
        raise RuntimeError("Layer 1 returned no features -- endpoint shape may have changed")
    content_d = json.dumps(payload_d, ensure_ascii=False).encode("utf-8")
    write_raw(RAW_DELETED, content_d,
              source="Fiskeridirektoratet Yggdrasil Akvakulturregisteret layer 1",
              url=f"{BASE}/{LAYER_DELETED}/query",
              params={"where": "1=1", "outFields": ",".join(FIELDS_DELETED)},
              n_records=len(payload_d["features"]), columns=FIELDS_DELETED)
    print(f"Wrote {RAW_DELETED.relative_to(ROOT)} ({len(payload_d['features'])} localities)")

    deleted = _normalise_deleted(pd.DataFrame(_props(payload_d)))
    for c in ("klareringsdato", "trukket_dato"):
        deleted[c] = _epoch_ms_to_date(deleted[c])
    deleted["registry_status"] = "withdrawn"
    deleted["fylke"] = harmonise_fylke(deleted["fylke"])
    deleted = _add_flags(deleted).sort_values("site_nr")
    deleted.to_csv(OUT_DELETED, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT_DELETED.relative_to(ROOT)} ({len(deleted)} rows)")

    # ---- summary --------------------------------------------------------
    print("\n--- layer 0 (active) ---")
    print("is_sea (SJØ + SALTVANN):", int(active["is_sea"].sum()), "of", len(active))
    print("is_commercial:", int(active["is_commercial"].sum()))
    print("permitted_for_salmon:", int(active["permitted_for_salmon"].sum()))
    print("is_matfisk:", int(active["is_matfisk"].sum()))
    print("is_slaktemerd:", int(active["is_slaktemerd"].sum()))
    print("is_special_purpose:", int(active["is_special_purpose"].sum()))
    print("special purpose tokens:",
          dict(active["special_purpose_tokens"].value_counts().head(8)))
    print("klareringsdato range:",
          active["klareringsdato"].min(), "->", active["klareringsdato"].max())
    print("cleared on/after 2021-01-01:",
          int((active["klareringsdato"] >= "2021-01-01").sum()))

    print("\n--- layer 1 (withdrawn) ---")
    print("trukket_dato range:",
          deleted["trukket_dato"].min(), "->", deleted["trukket_dato"].max())
    print("withdrawn on/after 2021-01-01:",
          int((deleted["trukket_dato"] >= "2021-01-01").sum()))
    print("of those, is_sea:",
          int((deleted["is_sea"] & (deleted["trukket_dato"] >= "2021-01-01")).sum()))

    if NYTEK_SITES.exists():
        nytek = set(pd.read_csv(NYTEK_SITES, encoding="utf-8-sig")["site_nr"])
        print(f"\nNYTEK join check: {int(active['site_nr'].isin(nytek).sum())} "
              f"of {len(nytek)} NYTEK sites found in layer 0")


if __name__ == "__main__":
    main()
