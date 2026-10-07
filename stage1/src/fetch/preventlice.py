"""
preventlice.no -- hydrodynamic model based site data (temperature, salinity,
current, oxygen, sea lice copepodite density, wave height), daily,
depth-resolved, per locality.

Downloads one CSV per NYTEK-certified site via preventlice.no's own public
download endpoint, found 2026-09-03 by inspecting the "Last ned radata
(CSV)" link on the site's own locality popup, in a real browser
(Chrome DevTools style network inspection). Plain GET request, no login,
no API key, no session cookie needed, confirmed working outside a browser
session too:

    https://preventlice.no/api/site-raw-csv?loc={site_nr}

Not every NYTEK site is necessarily covered by preventlice's own ~1061 site
grid. A site with no data returns HTTP 404 with a JSON detail message
("Ingen data for lokalitet {nr}."), not a server error -- these are
skipped and reported at the end, not treated as a failure worth stopping
the run over.

Resumable: skips any site_nr that already has a file in
data/raw/PreventLice/, so an interrupted or --limit-ed run can just be
restarted and it only fetches what is still missing.

Rate limited to one request per second. This is a small decision-support
tool, not a public bulk data API, no reason to hit it harder than a person
clicking through it by hand would.

Writes:
    data/raw/PreventLice/site_{site_nr}_raw.csv   one file per covered site
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
NYTEK_RAW = ROOT / "data" / "raw" / "nytek_certificates.json"
OUT_DIR = ROOT / "data" / "raw" / "PreventLice"

URL = "https://preventlice.no/api/site-raw-csv"
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}
DELAY_SECONDS = 1.0


def site_numbers() -> list[int]:
    if not NYTEK_RAW.exists():
        raise FileNotFoundError(f"{NYTEK_RAW} not found -- run src/fetch/nytek.py first")
    with open(NYTEK_RAW, encoding="utf-8") as f:
        records = json.load(f)
    nrs = []
    for r in records:
        nr = (r.get("installationCertificate") or {}).get("siteNr")
        if nr is not None:
            nrs.append(int(nr))
    return sorted(set(nrs))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None,
                         help="stop after this many NEW downloads (for testing)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sites = site_numbers()
    print(f"{len(sites)} NYTEK sites to check against preventlice.no\n")

    downloaded, skipped_existing, not_covered, errors = [], [], [], []

    for nr in sites:
        out_path = OUT_DIR / f"site_{nr}_raw.csv"
        if out_path.exists():
            skipped_existing.append(nr)
            continue
        if args.limit is not None and len(downloaded) >= args.limit:
            print(f"  reached --limit {args.limit}, stopping")
            break

        try:
            r = requests.get(URL, params={"loc": nr}, headers=HEADERS, timeout=30)
        except requests.RequestException as e:
            print(f"  {nr}: request failed ({e})")
            errors.append(nr)
            continue

        if r.status_code == 404:
            not_covered.append(nr)
        elif r.status_code == 200:
            out_path.write_bytes(r.content)
            downloaded.append(nr)
            print(f"  {nr}: downloaded ({len(r.content)} bytes)")
        else:
            print(f"  {nr}: unexpected status {r.status_code}")
            errors.append(nr)

        time.sleep(DELAY_SECONDS)

    print(f"\nDownloaded this run: {len(downloaded)}")
    print(f"Already had a file: {len(skipped_existing)}")
    print(f"Not covered by preventlice.no: {len(not_covered)}")
    print(f"Errors: {len(errors)}")
    if not_covered:
        print(f"\nSite numbers not covered: {not_covered}")
    if errors:
        print(f"\nSite numbers with errors, safe to just rerun the script: {errors}")


if __name__ == "__main__":
    main()
