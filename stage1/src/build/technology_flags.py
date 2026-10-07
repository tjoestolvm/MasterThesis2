"""
Cleaned technology signals per NYTEK site: lice barrier/removal equipment,
resolved closedness/submersible status, and a cross-check flag where the
certificate's own closedness tag disagrees with what the net design text
says.

Why this exists (see docs/kostnadskartlegging.md discussion, Aug 2026):
  - `productType` on auxiliary equipment is unreliable (CLAUDE.md, confirmed
    in nytek_sites.csv: underwater lights tagged LICE_SKIRT, real lice skirts
    hiding under OTHER). We classify from productName text instead.
  - `aux_names` in nytek_sites.csv is truncated at 500 chars -- for
    equipment-heavy sites this can silently drop items. We re-read the raw
    JSON here to get the full, untruncated equipment list per site.
  - `closedness` and `submersible_net` can hold multiple semicolon-joined
    values on one site (mixed enclosures). We resolve these with an explicit
    "most restrictive wins" rule instead of leaving them as their own
    category.
  - `closedness` itself can be wrong: the one site in the dataset whose net
    design literally says "Aquatraz" (a semi-closed product) is tagged
    OPEN. We do not attempt to silently correct closedness -- we flag
    disagreements between the tag and the net design text for a human to
    check.

Writes:
    data/processed/technology_flags.csv   one row per site_nr, join key
    for merging onto nytek_sites.csv.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "nytek_certificates.json"
SITES = ROOT / "data" / "processed" / "nytek_sites.csv"
OUT = ROOT / "data" / "processed" / "technology_flags.csv"

# --- keyword rules -----------------------------------------------------
# Matched against lowercased productName text. Keep these narrow and
# checkable -- each flag below records *which* string matched, so a wrong
# classification is easy to spot and fix, not a black box.

LICE_SKIRT_RE = re.compile(r"luseskj[oø]rt")
LICE_LASER_RE = re.compile(r"luselaser|laser.*lus|stingray")

# Vendor/technology names that show up in the free-text net_design field.
# Not a clean category (see discussion) -- just a cross-check against
# closedness. "nedsenk" catches nedsenket/nedsenkbar (submersible).
NET_TECH_RE = re.compile(
    r"aquatraz|nautilus|subsea|dypdrift|nedsenk", re.IGNORECASE
)

CLOSEDNESS_ORDER = {"CLOSED": 2, "SEMI_CLOSED": 1, "OPEN": 0}
SUBMERSIBLE_ORDER = {"SUBMERSIBLE": 2, "SEMI_SUBMERSIBLE": 1, "NONE": 0}


def resolve_multi(raw: str | float, order: dict[str, int]) -> tuple[str | None, bool]:
    """Collapse a semicolon-joined field to its most-restrictive single
    value. Returns (resolved_value, was_mixed)."""
    if not isinstance(raw, str) or not raw:
        return None, False
    parts = raw.split(";")
    if len(parts) == 1:
        return parts[0], False
    ranked = sorted(parts, key=lambda p: order.get(p, -1), reverse=True)
    return ranked[0], True


def classify_aux_equipment(aux: list[dict]) -> dict:
    """Full, untruncated pass over one site's auxiliary equipment, using
    productName text rather than the unreliable productType enum."""
    names = [str(a.get("productName") or "").strip() for a in aux]
    names = [n for n in names if n]
    lowered = " | ".join(names).lower()

    skirt_hits = [n for n in names if LICE_SKIRT_RE.search(n.lower())]
    laser_hits = [n for n in names if LICE_LASER_RE.search(n.lower())]

    return {
        "has_lice_skirt": bool(skirt_hits),
        "lice_skirt_evidence": " | ".join(skirt_hits)[:200] or None,
        "has_lice_laser": bool(laser_hits),
        "lice_laser_evidence": " | ".join(laser_hits)[:200] or None,
        "n_aux_equipment_full": len(names),
    }


def main() -> None:
    if not RAW.exists():
        raise FileNotFoundError(f"{RAW} not found -- run src/fetch/nytek.py first")
    if not SITES.exists():
        raise FileNotFoundError(f"{SITES} not found -- run src/fetch/nytek.py first")

    raw_certs = json.loads(RAW.read_text(encoding="utf-8"))
    sites = pd.read_csv(SITES, encoding="utf-8-sig")

    rows = []
    for r in raw_certs:
        ic = r.get("installationCertificate") or {}
        site_nr = ic.get("siteNr")
        cfg = ic.get("installationConfiguration") or {}
        aux = cfg.get("auxiliaryEquipments") or []
        rows.append({"site_nr": site_nr, **classify_aux_equipment(aux)})

    aux_df = pd.DataFrame(rows)

    out = sites[["site_nr", "closedness", "submersible_net", "net_design"]].merge(
        aux_df, on="site_nr", how="left"
    )

    out["closedness_resolved"], out["closedness_mixed"] = zip(
        *out["closedness"].apply(lambda v: resolve_multi(v, CLOSEDNESS_ORDER))
    )
    out["submersible_net_resolved"], out["submersible_net_mixed"] = zip(
        *out["submersible_net"].apply(lambda v: resolve_multi(v, SUBMERSIBLE_ORDER))
    )

    net_tech_hits = out["net_design"].fillna("").apply(
        lambda s: ";".join(sorted(set(m.lower() for m in NET_TECH_RE.findall(s))))
    )
    out["net_design_tech_keywords"] = net_tech_hits.replace("", None)

    # Flag, don't fix: closedness says OPEN but the net design text names a
    # known closed/semi-closed/submersible product. Worth a human look.
    out["technology_flag_mismatch"] = (
        (out["closedness_resolved"] == "OPEN") & out["net_design_tech_keywords"].notna()
    )

    cols = [
        "site_nr",
        "closedness", "closedness_resolved", "closedness_mixed",
        "submersible_net", "submersible_net_resolved", "submersible_net_mixed",
        "has_lice_skirt", "lice_skirt_evidence",
        "has_lice_laser", "lice_laser_evidence",
        "n_aux_equipment_full",
        "net_design_tech_keywords", "technology_flag_mismatch",
    ]
    out = out[cols].sort_values("site_nr")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(out)} rows)\n")

    print("Lice skirt (name-search):", out["has_lice_skirt"].sum(), "of", len(out))
    print("Lice laser (name-search):", out["has_lice_laser"].sum(), "of", len(out))
    print()
    print("Closedness, mixed-value sites:", out["closedness_mixed"].sum())
    print("Submersible, mixed-value sites:", out["submersible_net_mixed"].sum())
    print()
    print("Sites flagged OPEN vs. net_design tech keyword mismatch:",
          out["technology_flag_mismatch"].sum())
    print(out.loc[out["technology_flag_mismatch"],
                  ["site_nr", "closedness_resolved", "net_design_tech_keywords"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
