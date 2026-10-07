"""
Measured station depth and substrate from Fiskeridirektoratet's public
environmental-survey register (`envreportreg-public`).

    https://api.fiskeridir.no/envreportreg-public/v3/api-docs
    GET /api/v2/report/search?siteNumber=...
    GET /api/v2/report/{id}

This API is not the same thing as the Yggdrasil Miljøtilstand layer the repo
already uses. Yggdrasil gives report-level scalars; this gives the underlying
`measurements[]` array of **georeferenced station records**, each carrying
`depthMeters`, `bottomType`, sediment fractions and coordinates.

Why it matters: `depthMeters` is a *measured* water depth at a station under
or beside the cages. It replaces two rejected depth candidates -- PreventLice
profile depth, which is the vertical coordinate of a model grid and is hard
capped at 100 m, and NYTEK `max_anchor_depth_m`, which averages far deeper
because moorings run outside the cage footprint into deep water. Neither is
water depth under the cages; this is.

Two cautions carried into the build:

1. **Survey timing is regulated**, keyed to production state (`cause` is
   typically maximumLoad / beforeExposing), so the *presence* of a report is
   selected on how the site was farmed. `depthMeters` and `bottomType` are
   physical and not plausibly affected by that, but the B-survey *chemistry*
   (siteCondition, the group indices) is partly an outcome of stocking density
   and feed load and is deliberately not extracted here.

2. **Station placement is part of the survey design**, so any statistic built
   across stations is partly a design artefact. This module therefore records
   the full per-station distribution plus the station count and the report
   date, and leaves the choice of locality statistic to
   `src/build/site_depth.py`. It does not itself decide.

Rate limiting: serial, with retries. Concurrency was measured to fail at
roughly 54% at six threads against roughly 1% serial.

Writes:
    data/raw/envreportreg_reports.json    one record per report, raw payloads
    data/processed/env_station_depths.csv one row per station measurement
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
import requests

from src.fetch._provenance import write_raw
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "envreportreg_reports.json"
OUT = ROOT / "data" / "processed" / "env_station_depths.csv"
FRAME = ROOT / "data" / "processed" / "population_frame.csv"

BASE = "https://api.fiskeridir.no/envreportreg-public/api/v2"
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}

PAUSE = 0.35          # serial; measured ~1% failure at this rate
RETRIES = 3
# Per-call timeout. Kept short deliberately: a laptop that sleeps mid-request
# leaves the socket dead, and with a 90s timeout plus 3 retries a single
# locality could burn an hour before moving on. 20s is well above the observed
# 0.3-0.8s response time.
TIMEOUT_S = 20
CHECKPOINT_EVERY = 10   # was 25; smaller loss window on an interrupted run
# B surveys are the ones carrying station grids. Others (c, strom, strand)
# are fetched too when present, but only B reliably has measurements[].
WANTED_TYPES = ("b", "alt_b")


def _get(url: str, params: dict | None = None) -> dict | None:
    for attempt in range(RETRIES):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_S)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(PAUSE * (attempt + 2))
    return None


def search_site(site_nr: int) -> list[dict]:
    out, page = [], 0
    while True:
        j = _get(f"{BASE}/report/search",
                 {"siteNumber": site_nr, "page": page, "size": 100})
        if not j:
            break
        content = j.get("content", j if isinstance(j, list) else [])
        out.extend(content)
        # The response carries page/totalPages, not the Spring `last` flag.
        total_pages = j.get("totalPages")
        if not content or total_pages is None or page + 1 >= total_pages:
            break
        page += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=None,
                    help="only fetch the first N localities (for testing)")
    ap.add_argument("--resume", action="store_true",
                    help="skip localities already present in the raw file")
    args = ap.parse_args()

    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    sites = sorted(frame.loc[frame["in_rq1_population"], "site_nr"]
                   .astype(int).unique())
    if args.limit:
        sites = sites[:args.limit]

    store: dict[str, list] = {}
    if args.resume and RAW.exists():
        store = json.loads(RAW.read_text(encoding="utf-8"))
        sites = [s for s in sites if str(s) not in store]
        print(f"Resuming: {len(store)} localities already fetched, "
              f"{len(sites)} remaining")

    print(f"Fetching environmental reports for {len(sites)} localities "
          f"(serial, {PAUSE}s pause)\n")
    n_reports = 0
    for i, s in enumerate(sites, 1):
        found = search_site(s)
        detail = []
        for rep in found:
            rtype = str(rep.get("envExaminationType", "")).lower()
            if rtype not in WANTED_TYPES:
                continue
            # The search payload names it `reportId`; the detail payload `id`.
            rid = rep.get("reportId") or rep.get("id")
            if rid is None:
                continue
            d = _get(f"{BASE}/report/{rid}")
            if d:
                detail.append(d)
            time.sleep(PAUSE)
        store[str(s)] = detail
        n_reports += len(detail)
        time.sleep(PAUSE)
        if i % CHECKPOINT_EVERY == 0 or i == len(sites):
            print(f"  {i}/{len(sites)} localities, {n_reports} B reports")
            RAW.parent.mkdir(parents=True, exist_ok=True)
            RAW.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")

    content = json.dumps(store, ensure_ascii=False).encode("utf-8")
    write_raw(RAW, content,
              source="Fiskeridirektoratet envreportreg-public, B surveys",
              url=f"{BASE}/report/search",
              n_records=n_reports,
              note="One entry per locality; value is the list of full B-report "
                   "payloads including measurements[].")

    # ---- flatten to one row per station measurement ----------------------
    rows = []
    for site_nr, reports in store.items():
        for rep in reports:
            rdate = rep.get("measurementDate") or rep.get("examinationDate")
            for m in rep.get("measurements") or []:
                rows.append({
                    "site_nr": int(site_nr),
                    "report_id": rep.get("reportId") or rep.get("id"),
                    "measurement_date": rdate,
                    "cause": rep.get("cause"),
                    "station_no": m.get("stationMeasurementNumber"),
                    "depth_m": m.get("depthMeters"),
                    "lat": m.get("latitudeDecimal"),
                    "lon": m.get("longitudeDecimal"),
                    "bottom_type": m.get("bottomType"),
                    "hard_bottom_type": m.get("hardBottomType"),
                    "frac_clay": m.get("sedimentFractionClay"),
                    "frac_silt": m.get("sedimentFractionSilt"),
                    "frac_sand": m.get("sedimentFractionSand"),
                    "frac_gravel": m.get("sedimentFractionGravel"),
                    "frac_shellsand": m.get("sedimentFractionShellSand"),
                })
    st = pd.DataFrame(rows)
    if len(st):
        st["measurement_date"] = pd.to_datetime(st["measurement_date"],
                                                errors="coerce", format="mixed",
                                                utc=True).dt.tz_localize(None)
        st["iso_year"] = st["measurement_date"].dt.year.astype("Int16")
        st["in_window"] = st["iso_year"].between(FROM_YEAR, TO_YEAR)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    st.to_csv(OUT, index=False, encoding="utf-8-sig")

    print(f"\nWrote {RAW.relative_to(ROOT)}")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(st)} station measurements)")
    if len(st):
        d = st.dropna(subset=["depth_m"])
        print(f"\nstations with a depth: {len(d)} of {len(st)} "
              f"({100 * len(d) / len(st):.1f}%)")
        print(f"localities with any station depth: {d['site_nr'].nunique()} "
              f"of {len(store)}")
        iw = d[d["in_window"].fillna(False)]
        print(f"localities with an in-window ({FROM_YEAR}-{TO_YEAR}) depth: "
              f"{iw['site_nr'].nunique()}")


if __name__ == "__main__":
    main()
