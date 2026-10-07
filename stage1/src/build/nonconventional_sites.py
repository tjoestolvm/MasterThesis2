"""
Localities that are not conventional open-net production, with the evidence for each.

Stage 1 estimates lice burden under CONVENTIONAL farming, so localities that farm
with another production system are excluded from the estimation sample (they
remain in the neighbour universe: their fish still host lice). Evidence comes
from four public sources, each recorded per locality:

    NYTEK certificates (data/processed/technology_flags.csv): closedness,
        submersible net and net-design keywords
    Mattilsynet driftsplaner (data/raw/mattilsynet/): construction and submersibility
    Fiskeridirektoratet development licences (data/raw/development_licences/):
        active development licences and their current site connections
    Development project localities named in conversion decisions
        (docs/evidence/development_project_sites.csv)
    Aquaculture register purpose: 'UTVIKLING' among the purposes

Tiers (user decision 2026-10-07):
    1  different production system or development project      -> excluded
    2  submerged cage design installed                          -> excluded
    3  submersion capability only, contradictory NYTEK records  -> kept, flagged

NYTEK certificates date from 2024-2026, so equipment may postdate some years of
2021-2025; excluded localities are excluded in every year.

Writes:
    data/processed/nonconventional_sites.csv   one row per flagged locality
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
OUT = PROC / "nonconventional_sites.csv"

SUBMERGED_DESIGN = r"nautilus|nedsenk|subsea|dypdrift"
CLOSED_DESIGN = r"aquatraz"


def reasons() -> pd.DataFrame:
    rows = []

    def add(sites, tier, reason, source):
        rows.extend(dict(site_nr=int(s), tier=tier, reason=reason, source=source) for s in sites)

    t = pd.read_csv(PROC / "technology_flags.csv", encoding="utf-8-sig")
    keywords = t["net_design_tech_keywords"].fillna("").str.lower()
    mixed = (t["submersible_net"].fillna("").str.contains(";")
             | t["closedness"].fillna("").str.contains(";"))
    add(t.loc[t["closedness_resolved"].isin(["CLOSED", "SEMI_CLOSED"]), "site_nr"], 1,
        "closed or semi-closed construction", "NYTEK")
    add(t.loc[keywords.str.contains(CLOSED_DESIGN), "site_nr"], 1, "semi-closed design (Aquatraz)", "NYTEK")
    add(t.loc[keywords.str.contains(SUBMERGED_DESIGN), "site_nr"], 2, "submerged net design installed", "NYTEK")
    submersible = t["submersible_net_resolved"].isin(["SUBMERSIBLE", "SEMI_SUBMERSIBLE"])
    add(t.loc[submersible & ~mixed, "site_nr"], 2, "submersible net", "NYTEK")
    add(t.loc[submersible & mixed, "site_nr"], 3, "submersion capability, contradictory records", "NYTEK")

    plans = json.loads((RAW / "mattilsynet" / "driftsplaner_aktive_2026-10-06.json").read_text(encoding="utf-8"))
    for p in plans:
        application = next(v for k, v in p.items() if k.endswith("knad"))  # 'søknad'
        for tech in application.get("teknologier") or []:
            site = p["lokalitet"]["lokalitetsnummer"]
            if tech.get("konstruksjon") not in (None, "ÅPEN"):
                add([site], 1, f"construction {tech['konstruksjon']}", "Mattilsynet driftsplan")
            if tech.get("nedsenkbarhet") not in (None, "INGEN"):
                add([site], 3, f"submersibility {tech['nedsenkbarhet']}", "Mattilsynet driftsplan")

    connections = json.loads((RAW / "development_licences" / "fiskeridir_dev_site_connections.json")
                             .read_text(encoding="utf-8"))
    add({c["site_nr"] for c in connections if c["intention"] == "UTVIKLING"}, 1,
        "active development licence", "Fiskeridirektoratet licence API")
    projects = pd.read_csv(ROOT / "docs" / "evidence" / "development_project_sites.csv")
    for r in projects.itertuples():
        add([r.site_nr], 1, f"development project: {r.project} ({r.technology})", r.source)

    frame = pd.read_csv(PROC / "population_frame.csv", encoding="utf-8-sig")
    add(frame.loc[frame["special_purpose_tokens"].fillna("").str.contains("UTVIKLING"), "site_nr"].unique(),
        1, "development purpose in the register", "Aquaculture register")
    return pd.DataFrame(rows)


def main() -> None:
    r = reasons()
    names = (pd.read_csv(PROC / "akvakultur_lokaliteter.csv", encoding="utf-8-sig")
               .drop_duplicates("site_nr").set_index("site_nr")["navn"])
    out = (r.groupby("site_nr")
             .agg(tier=("tier", "min"),
                  reasons=("reason", lambda s: "; ".join(sorted(set(s)))),
                  sources=("source", lambda s: "; ".join(sorted(set(s)))))
             .reset_index())
    out.insert(1, "site_name", out["site_nr"].map(names))
    out.insert(3, "excluded", out["tier"] <= 2)
    out.sort_values(["tier", "site_nr"]).to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(out)} flagged localities")
    print(out.groupby(["tier", "excluded"]).size().rename("localities").to_string())


if __name__ == "__main__":
    main()
