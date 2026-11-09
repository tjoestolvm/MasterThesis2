"""PreventLice site files: daily, depth-resolved model data per site.

preventlice.no distributes the Institute of Marine Research's hydrodynamic model output
(NorFjords160 and NorKyst800: temperature, salinity, current) and its salmon lice dispersion
model (copepodid density, Myksvoll et al. 2018), 2020-2025. The site file is the page's
'Last ned rådata (CSV)' download:

    https://preventlice.no/api/site-raw-csv?loc={site_nr}

Files are copied from a local cache when one is given (a folder of site_{nr}_raw.csv files fetched
earlier from the same endpoint), otherwise downloaded with --download (one request per second).
Every file is recorded in data/PreventLice/MANIFEST.csv with its size and SHA-256. The site files
are not committed (about 5 MB each); the manifest is.

    python fetch_preventlice.py --cache <folder>          copy the files for data/sites/cycles.csv
    python fetch_preventlice.py --download                download the ones still missing
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import shutil
import time
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/PreventLice"
URL = "https://preventlice.no/api/site-raw-csv"
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure(sites, cache=None, download=False):
    """Make site_{nr}_raw.csv available for each site; return the sites still missing."""
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "MANIFEST.csv"
    columns = ["site", "file", "bytes", "sha256", "source_url", "obtained"]
    # One row per site, keyed by site number, so a new row replaces the old one and nothing else.
    rows = ({int(r["site"]): r for r in pd.read_csv(manifest_path).to_dict("records")}
            if manifest_path.exists() else {})
    missing = []
    for site in sorted(set(int(s) for s in sites)):
        target = OUT / f"site_{site}_raw.csv"
        if target.exists():
            if site in rows:
                continue
            # A file already here but not in the manifest (placed by hand or by an earlier run): record it.
            stamp = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
            obtained = f"present locally, file dated {stamp}"
        else:
            source = Path(cache) / target.name if cache else None
            if source is not None and source.exists():
                shutil.copy2(source, target)
                stamp = datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
                obtained = f"copied from local cache, downloaded {stamp}"
            elif download:
                r = requests.get(URL, params={"loc": site}, headers=HEADERS, timeout=300)
                time.sleep(1.0)
                if r.status_code != 200:
                    missing.append(site)
                    continue
                target.write_bytes(r.content)
                obtained = f"downloaded {datetime.now(timezone.utc):%Y-%m-%d}"
            else:
                missing.append(site)
                continue
        rows[site] = dict(zip(columns, [site, target.name, target.stat().st_size, sha256(target),
                                        f"{URL}?loc={site}", obtained]))
    pd.DataFrame([rows[s] for s in sorted(rows)], columns=columns).to_csv(manifest_path, index=False)
    return missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Copy or download PreventLice files for the selected cycles.")
    parser.add_argument("--cache", help="folder with site_{nr}_raw.csv files fetched earlier")
    parser.add_argument("--download", action="store_true", help="download files missing from the cache")
    args = parser.parse_args()
    sites = pd.read_csv(ROOT / "data/sites/cycles.csv").locality_id
    left = ensure(sites, args.cache, args.download)
    print(f"{len(set(sites)) - len(left)} site files available; missing: {left or 'none'}")
