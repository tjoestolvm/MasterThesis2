"""
Licence register (tillatelser) for salmon grow-out in the production areas with capacity cut by
the traffic-light system, from Fiskeridirektoratet's open aquaculture API.

Each licence carries its original capacity (`capacity.accumulated`, tonnes MTB) and its current
capacity (`capacity.current`); the difference is the capacity cut under produksjonsområdeforskriften
§ 9, which § 14 lets the holder use in closed units meeting § 15, within the biomass cap the licence
belongs to. The API returns at most 100 licences per request; every page is stored verbatim:

    fiskeridir_licences/po{area}_{start}.json

Areas: 3, 4 and 5, the only areas cut so far (2020: PO4, PO5; 2022 and 2024: PO3, PO4;
2026: PO3, not yet in force).
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

from src.fetch._provenance import write_manifest, write_raw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "fiskeridir_licences"
API = "https://api.fiskeridir.no/pub-aqua/api/v1/licenses"
SOURCE = "Fiskeridirektoratet open aquaculture API (pub-aqua), licences"
AREAS = (3, 4, 5)
PAGE = 100


def main() -> None:
    for area in AREAS:
        start = 0
        while True:
            params = {"production-area-code": area, "range": f"{start}-{start + PAGE - 1}"}
            url = f"{API}?production-area-code={area}&range={start}-{start + PAGE - 1}"
            with urllib.request.urlopen(url, timeout=120) as r:
                body = r.read()
            records = json.loads(body.decode("utf-8"))
            write_raw(OUT / f"po{area}_{start}.json", body, source=SOURCE, url=API, params=params,
                      n_records=len(records), note="capacity.accumulated = original, capacity.current = after cuts")
            if len(records) < PAGE:
                break
            start += PAGE
    write_manifest()


if __name__ == "__main__":
    main()
