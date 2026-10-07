"""
NYTEK23 installation certificates -> one row per site.

Writes:
    data/raw/nytek_certificates.json    raw API response, untouched
    data/processed/nytek_sites.csv      flat table, ready for analysis

Endpoint: https://api.fiskeridir.no/nytek-public/api/v3/certificates
Licence: NLOD.

Known data quality issues (see docs/data_catalogue.md):
  - productType on auxiliary equipment is inconsistently filled in
  - submersibleGrade describes certified capability, not actual operation
  - coverage is partial: NYTEK23 is phased in on recertification
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "nytek_certificates.json"
OUT = ROOT / "data" / "processed" / "nytek_sites.csv"

BASE = "https://api.fiskeridir.no/nytek-public/api/v3/certificates"
HEADERS = {"User-Agent": "NHH-masterthesis-2026 (tjostolv.midtskog@student.nhh.no)"}
PAUSE = 0.4


# --- fetch -----------------------------------------------------------------

def fetch_all(size: int = 20) -> list[dict]:
    out: list[dict] = []
    page = 0
    while True:
        r = requests.get(BASE, params={"page": page, "size": size},
                         headers=HEADERS, timeout=60)
        r.raise_for_status()
        data = r.json()
        out.extend(data["content"])
        total = data.get("totalPages", 1)
        print(f"  page {page + 1}/{total}  ({len(out)} certificates)")
        page += 1
        if page >= total:
            break
        time.sleep(PAUSE)
    return out


# --- helpers ---------------------------------------------------------------

def current_at(survey: dict, depth: int, period: int) -> float | None:
    for dc in (survey.get("currentCondition") or {}).get("designCurrents") or []:
        if dc.get("depth") == depth:
            for dv in dc.get("designVelocities") or []:
                if dv.get("returnPeriodInYears") == period:
                    v = dv.get("value")
                    return round(v, 3) if v is not None else None
    return None


def wave_hs(survey: dict, wave_type: str, period: int) -> float | None:
    hits = []
    for dw in (survey.get("waveCondition") or {}).get("designWaves") or []:
        if dw.get("type") != wave_type:
            continue
        for w in dw.get("waves") or []:
            if w.get("returnPeriodInYears") == period and w.get("hs") is not None:
                hits.append(w["hs"])
    return max(hits) if hits else None


def wind(survey: dict, period: int) -> float | None:
    for ms in (survey.get("windCondition") or {}).get("maxSpeed") or []:
        if ms.get("returnPeriodInYears") == period:
            return ms.get("value")
    return None


def distinct(items: list[dict], field: str) -> str:
    vals = sorted({str(x.get(field)) for x in items if x.get(field) is not None})
    return ";".join(vals)


def max_anchor_depth(systems: list[dict]) -> int | None:
    depths = []
    for ms in systems or []:
        unit = ms.get("mooredUnit") or {}
        for c in unit.get("mooringCoordinates") or []:
            d = (c.get("bottom") or {}).get("depth")
            if isinstance(d, (int, float)):
                depths.append(d)
    return max(depths) if depths else None


def centroid(areas: list[dict], area_type: str = "PRODUCTION_UNIT"):
    for a in areas or []:
        if a.get("areaType") != area_type:
            continue
        coords = a.get("coordinates") or []
        lats = [c["lat"] for c in coords if c.get("lat") is not None]
        lngs = [c["lng"] for c in coords if c.get("lng") is not None]
        if lats and lngs:
            return round(sum(lats) / len(lats), 5), round(sum(lngs) / len(lngs), 5)
    return None, None


# --- flatten ---------------------------------------------------------------

def flatten(record: dict) -> dict[str, Any]:
    ic = record.get("installationCertificate") or {}
    survey = ic.get("siteSurvey") or {}
    cfg = ic.get("installationConfiguration") or {}
    enclosures = cfg.get("enclosures") or []
    floaters = cfg.get("floaters") or []
    aux = cfg.get("auxiliaryEquipments") or []

    lat, lng = centroid(ic.get("installationAreas"))

    # Search product names, not productType: the enum is unreliable
    # (underwater lights are tagged LICE_SKIRT in several records).
    aux_names = " ".join(str(a.get("productName") or "") for a in aux).lower()
    has_lice_skirt = "luseskjørt" in aux_names or "luseskjort" in aux_names

    return {
        "site_nr": ic.get("siteNr"),
        "site_name": ic.get("siteName"),
        "company": (ic.get("licenseHolder") or {}).get("name"),
        "org_nr": (ic.get("licenseHolder") or {}).get("orgNr"),
        "lat": lat,
        "lng": lng,
        "cert_issued": ic.get("issueDate"),
        "cert_expires": ic.get("expiryDate"),
        "inspection_body": (ic.get("accreditedInspectionBody") or {}).get("name"),
        "cages_max": ic.get("productionUnitsMax"),
        "cages_present": ic.get("productionUnitsPresent"),
        # technology
        "closedness": distinct(enclosures, "degreeOfClosedness"),
        "submersible_net": distinct(enclosures, "submersibleGrade"),
        "submersible_floater": distinct(floaters, "submersibleGrade"),
        "net_design": distinct(enclosures, "layoutDesign"),
        "net_material": distinct(enclosures, "material"),
        "net_depth_m": max([e.get("depth") for e in enclosures if e.get("depth")],
                           default=None),
        "net_volume_m3": max([e.get("volume") for e in enclosures if e.get("volume")],
                             default=None),
        "circumference_m": max([e.get("circumference") for e in enclosures
                                if e.get("circumference")], default=None),
        "n_net_types": len(enclosures),
        # site conditions
        "current_5m_10y": current_at(survey, 5, 10),
        "current_5m_50y": current_at(survey, 5, 50),
        "current_15m_10y": current_at(survey, 15, 10),
        "current_15m_50y": current_at(survey, 15, 50),
        "hs_wind_10y": wave_hs(survey, "WIND_WAVES", 10),
        "hs_wind_50y": wave_hs(survey, "WIND_WAVES", 50),
        "hs_combined_50y": wave_hs(survey, "COMBINED_WAVES", 50),
        "wind_50y": wind(survey, 50),
        "ice_thickness_mm": ((survey.get("iceCondition") or {})
                             .get("designIce") or {}).get("iceThickness"),
        "bottom_description": (survey.get("bottomCondition") or {}).get("description"),
        "max_anchor_depth_m": max_anchor_depth(cfg.get("mooringSystems")),
        "survey_date": survey.get("issueDate"),
        # equipment
        "has_lice_skirt": has_lice_skirt,
        "n_aux_equipment": len(aux),
        "aux_types": ";".join(sorted({str(a.get("productType")) for a in aux})),
        "aux_names": " | ".join(str(a.get("productName") or "").strip()
                                for a in aux)[:500],
    }


# --- main ------------------------------------------------------------------

def main() -> None:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    print("Fetching NYTEK23 certificates...")
    raw = fetch_all()
    RAW.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {RAW.relative_to(ROOT)} ({len(raw)} certificates)")

    df = pd.DataFrame([flatten(r) for r in raw]).sort_values("site_nr")
    df = df.reset_index(drop=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(df)} rows)\n")

    print("CLOSEDNESS")
    print(df["closedness"].value_counts(dropna=False).to_string())
    print("\nSUBMERSIBLE (net)")
    print(df["submersible_net"].value_counts(dropna=False).to_string())
    print("\nSUBMERSIBLE (floater)")
    print(df["submersible_floater"].value_counts(dropna=False).to_string())
    print(f"\nSites with lice skirt: {df['has_lice_skirt'].sum()} of {len(df)}")
    print("\nEXPOSURE (50-year return period)")
    print(df[["current_5m_50y", "hs_wind_50y", "wind_50y",
              "max_anchor_depth_m"]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
