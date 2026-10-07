"""
Development licences (utviklingstillatelser) from Fiskeridirektoratet.

Development licences (2015-2017 scheme) were tied to new production technology:
offshore structures, closed and semi-closed units, submerged cages. A locality
farmed under such a licence is not conventional open-net production, but the
registry purpose field shows it only while the licence is active: after
conversion the licences become ordinary commercial licences (for example Ocean
Farming's Ocean Farm 1 at Hambranden, licences TR-F-0012 to TR-F-0019).

Fetched here, verbatim:
    fiskeridir_utviklingstillatelser.html        the decision overview page (all
                                                 applicants, grants, conversions)
    fiskeridir_dev_licences_active.json          licences with intention UTVIKLING
    fiskeridir_converted_project_licences.json   licences of the dedicated project
                                                 companies whose licences were converted
    fiskeridir_dev_site_connections.json         current site connections of all of these
    konvertering_*.pdf                           the conversion decisions, which name
                                                 the original project localities

The API returns only current site connections, so localities used before a
conversion come from the decisions; they are listed with their source in
docs/evidence/development_project_sites.csv.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from src.fetch._provenance import write_manifest, write_raw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "development_licences"
PAGE = "https://www.fiskeridir.no/akvakultur/utviklingstillatelser"
API = "https://api.fiskeridir.no/pub-aqua/api/v1"
SOURCE = "Fiskeridirektoratet"
# Project companies whose development licences were converted to ordinary licences.
# Converted licences held by large operators (MNH/SalMar, Nordlaks) are not listed:
# their licences are now pooled with ordinary ones, so their project localities are
# taken from the conversion decisions instead.
CONVERTED_PROJECT_COMPANIES = ["OCEAN FARMING AS", "AKVAFUTURE AS", "ARCTIC OFFSHORE FARMING AS",
                               "ATLANTIS SUBSEA FARMING AS"]


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "nhh-thesis-stage1/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def licences(query: str) -> list[dict]:
    """All licences matching a query; the API returns at most 100 per request."""
    out = []
    for start in range(0, 5000, 100):
        page = json.loads(get(f"{API}/licenses?{query}&range={start}-{start + 99}"))
        if not isinstance(page, list) or not page:
            break
        out += page
        if len(page) < 100:
            break
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    html = get(PAGE)
    write_raw(OUT / "fiskeridir_utviklingstillatelser.html", html, source=SOURCE, url=PAGE,
              note="Decision overview for development licence applications")

    active = licences("intention=UTVIKLING")
    write_raw(OUT / "fiskeridir_dev_licences_active.json",
              json.dumps(active, ensure_ascii=False, indent=1).encode("utf-8"),
              source=SOURCE, url=f"{API}/licenses", params={"intention": "UTVIKLING"},
              n_records=len(active))

    converted = []
    for company in CONVERTED_PROJECT_COMPANIES:
        converted += licences("legal-entity-name=" + urllib.parse.quote(company))
    write_raw(OUT / "fiskeridir_converted_project_licences.json",
              json.dumps(converted, ensure_ascii=False, indent=1).encode("utf-8"),
              source=SOURCE, url=f"{API}/licenses",
              params={"legal-entity-name": CONVERTED_PROJECT_COMPANIES}, n_records=len(converted))

    connections = []
    for lic in active + converted:
        nr = lic["licenseNr"]
        for c in json.loads(get(f"{API}/licenses/{urllib.parse.quote(nr)}/site-connections")):
            d = c["connectionDetail"]
            connections.append(dict(licence_nr=nr, holder=lic["legalEntityName"],
                                    intention=lic["type"]["intentionValue"],
                                    site_nr=int(d["siteNr"]), site_name=d["siteName"],
                                    valid_from=d["validFrom"], valid_until=d["validUntil"]))
    write_raw(OUT / "fiskeridir_dev_site_connections.json",
              json.dumps(connections, ensure_ascii=False, indent=1).encode("utf-8"),
              source=SOURCE, url=f"{API}/licenses/{{license-nr}}/site-connections",
              n_records=len(connections), note="Current connections only; the API keeps no history")

    page = html.decode("utf-8", errors="ignore")
    for href in re.findall(r'href="([^"]+)"[^>]*>\s*Konvertering', page):
        url = "https://www.fiskeridir.no" + href
        name = "konvertering_" + re.sub(r"[^A-Za-z0-9.]+", "_", urllib.parse.unquote(href.split("/")[-1]))
        write_raw(OUT / name[:120], get(url), source=SOURCE, url=url, note="Conversion decision")

    write_manifest()
    print(f"{len(active)} active development licences, {len(converted)} converted project licences, "
          f"{len(connections)} site connections")


if __name__ == "__main__":
    main()
