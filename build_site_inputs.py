"""Build the simulation's site inputs from the original sources.

Sources (all national, no manual export):
  stage1/data/raw/barentswatch_lice_{year}.csv        BarentsWatch fishhealth API, weekly lice reports
  stage1/data/raw/barentswatch_treatments_{year}.csv  BarentsWatch fishhealth API, treatment records
  stage1/simple/site_year.csv                         Chapter 5 population: conventional salmon grow-out sites
  stage1/data/raw/nytek_certificates.json             NYTEK: production-unit positions per site
  PreventLice site files (see fetch_preventlice.py)   modelled temperature and copepodid density by depth

Writes:
  data/sites/site_weeks.csv   weekly rows per selected site, in the format io.load_site_data reads
  data/sites/cycles.csv       one row per selected production cycle

A cycle is selected when the site is conventional, has a NYTEK certificate with its number of
production-unit positions, has a PreventLice profile down to 35 m (the semi-closed intake), and the
cycle is complete in the lice reports (a fallow week before stocking and after the last fish) with
stocking from 2024. From 2024 the reports give the treatment method and the number of cages treated;
before 2024 non-medicinal treatments were reported only as 'ikke-medikamentell'.
"""
from pathlib import Path
import json
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model.io import load_site_data
from aquaculture_model.validation import detect_cycles
from fetch_preventlice import ensure

RAW = ROOT / "stage1/data/raw"
PREVENTLICE = ROOT / "data/PreventLice"
OUT = ROOT / "data/sites"
YEARS = (2023, 2024, 2025)          # 2023 gives the fallow week before stockings early in 2024
FIRST_STOCKING = pd.Timestamp("2024-01-01")
MIN_DEPTH_M = 35
MIN_CYCLE_WEEKS = 30                # shorter active runs are not grow-out cycles (e.g. transfers)


def iso_monday(year, week):
    return pd.to_datetime(year.astype(str) + "-W" + week.astype(str).str.zfill(2) + "-1", format="%G-W%V-%u")


def weekly_lice():
    cols = {"Lokalitetsnummer": "locality_id", "Lokalitetsnavn": "locality_name", "År": "year", "Uke": "week",
            "Voksne hunnlus": "adult_female_lice", "Sjøtemperatur": "temperature_celsius",
            "Trolig uten fisk": "empty", "ProduksjonsområdeId": "production_area_code"}
    d = pd.concat(pd.read_csv(RAW / f"barentswatch_lice_{y}.csv", encoding="utf-8-sig", low_memory=False,
                              usecols=list(cols)) for y in YEARS).rename(columns=cols)
    d["week_label"] = iso_monday(d.year, d.week).dt.strftime("%Y-%m-%d")
    d["is_fallow"] = d.pop("empty").map({"Ja": "true", "Nei": "false"})
    return d.drop_duplicates(["locality_id", "year", "week"])


def weekly_treatments():
    """One event per treatment record; exact duplicate records are dropped."""
    t = pd.concat(pd.read_csv(RAW / f"barentswatch_treatments_{y}.csv", encoding="utf-8-sig") for y in YEARS)
    t = t.drop_duplicates()
    cages = t["Antall merder"].where(t.Omfang.eq("deler av lokaliteten") & t["Antall merder"].gt(0))
    t["note"] = "Omfang: " + t.Omfang.fillna("") + cages.map(lambda n: f"; Antall merder: {int(n)}" if pd.notna(n) else "")
    t["method"] = t["Type behandling"].fillna(t.Tiltak)      # before 2024: 'ikke-medikamentell' only
    t["product"] = t.Virkestoff.fillna("")
    g = t.groupby(["Lokalitetsnummer", "År", "Uke"])
    out = pd.DataFrame({"intervention_count": g.size(),
                        "intervention_action_types": g.Tiltak.agg(" | ".join),
                        "intervention_methods": g.method.agg(" | ".join),
                        "intervention_products": g["product"].agg(lambda p: " | ".join(x for x in p if x)),
                        "intervention_notes": g.note.agg(" | ".join)}).reset_index()
    return out.rename(columns={"Lokalitetsnummer": "locality_id", "År": "year", "Uke": "week"})


def production_units():
    """Production-unit positions per site from the most recent NYTEK installation certificate."""
    rows = []
    for c in json.loads((RAW / "nytek_certificates.json").read_text(encoding="utf-8")):
        cert = c.get("installationCertificate") or {}
        if cert.get("productionUnitsMax"):
            rows.append(dict(locality_id=cert["siteNr"], issued=cert.get("issueDate") or "",
                             site_cages=int(cert["productionUnitsMax"])))
    return (pd.DataFrame(rows).sort_values("issued").drop_duplicates("locality_id", keep="last")
            .set_index("locality_id").site_cages)


def preventlice_depth(site):
    path = PREVENTLICE / f"site_{site}_raw.csv"
    return pd.read_csv(path, usecols=["depth"]).depth.max() if path.exists() else float("nan")


def main(cache=None):
    OUT.mkdir(parents=True, exist_ok=True)
    population = pd.read_csv(ROOT / "stage1/simple/site_year.csv")
    conventional = set(population.loc[population.conventional, "site_nr"])
    units = production_units()
    weeks = weekly_lice().merge(weekly_treatments(), on=["locality_id", "year", "week"], how="left")
    weeks["intervention_count"] = weeks.intervention_count.fillna(0).astype(int)
    weeks = weeks[weeks.locality_id.isin(conventional & set(units.index))].sort_values(["locality_id", "year", "week"])
    columns = ["locality_id", "locality_name", "production_area_code", "year", "week", "week_label",
               "adult_female_lice", "temperature_celsius", "is_fallow", "intervention_count",
               "intervention_action_types", "intervention_methods", "intervention_products", "intervention_notes"]
    path = OUT / "site_weeks.csv"
    weeks[columns].to_csv(path, sep=";", index=False)

    cycles, counts = [], dict(conventional_with_nytek=weeks.locality_id.nunique())
    for site, g in weeks.groupby("locality_id"):
        c = detect_cycles(load_site_data(path, site))
        c = c[c.complete_cycle & c.cycle_start.ge(FIRST_STOCKING)]
        for r in c.itertuples():
            cycles.append(dict(locality_id=site, locality_name=g.locality_name.iloc[-1],
                               production_area_code=int(g.production_area_code.dropna().iloc[-1]),
                               site_cages=int(units[site]), stocked=r.cycle_start.date(),
                               last_active_week=r.cycle_last_active_week.date(),
                               observed_fallow_start=r.observed_fallow_start.date(),
                               active_weeks=int(r.active_weeks_observed)))
    cycles = pd.DataFrame(cycles)
    cycles = cycles[cycles.active_weeks.ge(MIN_CYCLE_WEEKS)]
    counts["complete_cycles_from_2024"] = len(cycles)
    ensure(cycles.locality_id, cache=cache)  # PreventLice files for the candidate sites
    cycles["preventlice_max_depth_m"] = cycles.locality_id.map(preventlice_depth)
    counts["with_preventlice_file"] = int(cycles.preventlice_max_depth_m.notna().sum())
    cycles = cycles[cycles.preventlice_max_depth_m.ge(MIN_DEPTH_M)]
    counts["with_profile_to_35m"] = len(cycles)
    cycles.sort_values(["production_area_code", "locality_id", "stocked"]).to_csv(OUT / "cycles.csv", index=False)
    print(" -> ".join(f"{k}: {v}" for k, v in counts.items()))
    print(f"Selected cycles: {len(cycles)} at {cycles.locality_id.nunique()} sites")
    print(cycles.groupby("production_area_code").size().to_string())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build site inputs from BarentsWatch, NYTEK and PreventLice.")
    parser.add_argument("--preventlice-cache", help="folder with PreventLice site files fetched earlier")
    main(parser.parse_args().preventlice_cache)
