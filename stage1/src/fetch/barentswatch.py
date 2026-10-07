"""
BarentsWatch Fishhealth API -- weekly sea lice counts and lice treatments,
per locality, for all of Norway.

This fetcher is national and has no NYTEK dependency. Until 2026-09-17 it
required `nytek_sites.csv` to exist and filtered the national export down to
NYTEK sites before writing, which put hard rule 8 in breach at the earliest
point in the pipeline. NYTEK covers 516 of 948 candidate localities and the
coverage is not random (46.0% in the bottom capacity quartile against 60.7% in
Q3; 30.0% in Agder against 58.5% in Rogaland). NYTEK is now joined downstream as
a covariate with an explicit `has_nytek_certificate` flag, never as a row filter.

Raw files are the response bytes, verbatim. The previous version did
`pd.read_csv(...)` then `df.to_csv(...)` while its docstring claimed the export
was untouched. That round-trip re-infers dtypes on every run and is what made
`Lusegrense uke` object in 2021/2022/2025 and float64 in 2023/2024, and
`Kommunenummer` float64 in three years and int64 in two. The dtype drift was ours,
not BarentsWatch's.

No processed output is written here. Cleaning, typing and joining belong in
src/build/site_week_panel.py, which owns the schema contract.

Analysis window: 2021-2025, fixed as FROM_YEAR / TO_YEAR below. This is a
sample-selection decision, not a convenience default -- two full traffic-light
rounds, after the 2017 regime change, contemporaneous with the cost sources. It
previously lived only as `--from-year` `default=2023`, which `run_all.py` never
overrode, so the documented dataset was not reproducible by the documented
command. See docs/REBUILD_DECISIONS.md, 2026-09-17.

Auth: OAuth2 client-credentials against id.barentswatch.no. Requires
BARENTSWATCH_CLIENT_ID and BARENTSWATCH_CLIENT_SECRET in a local .env file
(gitignored; see .env.example) -- register a client at developer.barentswatch.no.
This is the only source in the pipeline that needs credentials.

Join key: BarentsWatch's `Lokalitetsnummer` is the same Akvakulturregisteret
locality number as NYTEK's `site_nr` -- confirmed directly against a real
site (10029) on 2026-08-20, not assumed.

Endpoint doc: https://www.barentswatch.no/bwapi/openapi/fishhealth/openapi.json

Writes:
    data/raw/barentswatch_lice_{year}.csv         response bytes, verbatim
    data/raw/barentswatch_treatments_{year}.csv   response bytes, verbatim
    plus a .meta.json provenance sidecar per file
"""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

from src.fetch._provenance import write_raw, write_manifest

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

TOKEN_URL = "https://id.barentswatch.no/connect/token"
DOWNLOAD_URL = "https://www.barentswatch.no/bwapi/v1/geodata/download/fishhealth"
HEADERS_BASE = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}

REPORT_TYPES = {"lice": "Lice", "treatments": "Treatments"}

# Analysis window -- a documented sample-selection decision, not a default.
FROM_YEAR = 2021
TO_YEAR = 2025


def iso_weeks_in_year(year: int) -> int:
    """52 or 53. A year has 53 ISO weeks iff 28 December falls in week 53."""
    return date(year, 12, 28).isocalendar()[1]


def get_token() -> str:
    load_dotenv(ROOT / ".env")
    client_id = os.environ.get("BARENTSWATCH_CLIENT_ID")
    client_secret = os.environ.get("BARENTSWATCH_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError(
            "BARENTSWATCH_CLIENT_ID / BARENTSWATCH_CLIENT_SECRET not set in .env -- "
            "copy .env.example and register a client at developer.barentswatch.no"
        )
    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "api",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def fetch_year(token: str, report_type: str, year: int) -> tuple[bytes, dict]:
    """Return the raw response bytes and the request params used."""
    # toweek must follow the ISO calendar. It was hard-coded to 52, which is
    # lossless for 2021-2025 but silently drops week 53 in a 53-week year
    # such as 2020 or 2026.
    params = {
        "reporttype": REPORT_TYPES[report_type],
        "filetype": "Csv",
        "fromyear": year, "fromweek": 1,
        "toyear": year, "toweek": iso_weeks_in_year(year),
    }
    r = requests.get(
        DOWNLOAD_URL,
        params=params,
        headers={**HEADERS_BASE, "Authorization": f"Bearer {token}"},
        timeout=180,
    )
    r.raise_for_status()
    return r.content, params


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-year", type=int, default=FROM_YEAR,
                        help=f"default {FROM_YEAR} (documented analysis window)")
    parser.add_argument("--to-year", type=int, default=TO_YEAR,
                        help=f"default {TO_YEAR} (documented analysis window)")
    args = parser.parse_args()
    years = range(args.from_year, args.to_year + 1)

    if (args.from_year, args.to_year) != (FROM_YEAR, TO_YEAR):
        print(f"NOTE: window {args.from_year}-{args.to_year} differs from the "
              f"documented analysis window {FROM_YEAR}-{TO_YEAR}.\n")

    RAW.mkdir(parents=True, exist_ok=True)
    token = get_token()
    print(f"Authenticated. Fetching {len(years)} year(s) x 2 report types "
          f"(national, no site filter)...\n")

    for key in ("lice", "treatments"):
        for year in years:
            content, params = fetch_year(token, key, year)
            path = RAW / f"barentswatch_{key}_{year}.csv"
            # Row count from the bytes, without a parse that could alter them.
            n_records = max(content.count(b"\n") - 1, 0)
            write_raw(path, content,
                      source=f"BarentsWatch fishhealth {REPORT_TYPES[key]}",
                      url=DOWNLOAD_URL, params=params,
                      n_records=n_records, auth_required=True,
                      note="Response bytes verbatim. Do not re-serialise via pandas.")
            print(f"  {key} {year}: {len(content):>10,} bytes, "
                  f"~{n_records:>6,} rows, weeks 1-{params['toweek']}")

    print(f"\nWrote {write_manifest().relative_to(ROOT)}")


if __name__ == "__main__":
    main()
