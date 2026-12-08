"""Build the simulation's site inputs from the original sources.

Sources (all national, no manual export):
  stage1/data/raw/barentswatch_lice_{year}.csv        BarentsWatch fishhealth API, weekly lice reports
  stage1/data/raw/barentswatch_treatments_{year}.csv  BarentsWatch fishhealth API, treatment records
  stage1/simple/site_year.csv                         Chapter 5 population: conventional salmon grow-out sites
  stage1/data/raw/nytek_certificates.json             NYTEK: production-unit positions per site
  stage1/data/raw/akvakulturregisteret.geojson        site capacity (MTB), to estimate positions without NYTEK
  stage1/data/raw/fiskeridir_licences/                licence register, PO3-5: capacity cut per licence and holder
  PreventLice site files (see fetch_preventlice.py)   modelled temperature and copepodid density by depth

Writes:
  data/sites/site_weeks.csv             weekly rows per selected site, in the format io.load_site_data reads
  data/sites/cycles.csv                 one row per selected production cycle
  data/sites/treatment_averages.json    averages from the 2024-25 treatment records (see treatment_averages)

A cycle is selected when the site is conventional (Chapter 5 population), has a PreventLice profile
down to 35 m (the semi-closed intake), and the cycle is complete in the lice reports (a fallow week
before stocking and after the last fish) with stocking from 2020 (PreventLice starts on 1 January 2020)
and at least 30 active weeks. From 2024 the reports give the treatment method and the number of cages
treated; before 2024 non-medicinal treatments were reported only as 'ikke-medikamentell' and partial
treatments without a cage count. The model fills these gaps with the averages of the 2024-25 records.

The number of cage positions at a site (the denominator of 'k cages treated') comes from the NYTEK
certificate; where a site has none, it is estimated from the site's MTB with the median positions per
tonne of MTB at NYTEK sites, and is at least the largest k the site has reported (see site_positions).
"""
from pathlib import Path
import json
import math
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from aquaculture_model.cycles import detect_cycles
from aquaculture_model.treatments import treatment_events
from fetch_preventlice import ensure

RAW = ROOT / "stage1/data/raw"
PREVENTLICE = ROOT / "data/PreventLice"
OUT = ROOT / "data/sites"
YEARS = (2019, 2020, 2021, 2022, 2023, 2024, 2025)  # 2019 only shows the fallow before 2020 stockings
DETAILED_YEARS = (2024, 2025)       # method and number of cages reported
FIRST_STOCKING = pd.Timestamp("2020-01-01")         # PreventLice starts on 1 January 2020
MIN_DEPTH_M = 35
MIN_CYCLE_WEEKS = 30                # shorter active runs are not grow-out cycles (e.g. transfers)
KNOWN_NONMEDICINAL = {"mekanisk behandling": "mechanical", "termisk behandling": "thermal",
                      "ferskvannsbehandling": "freshwater"}
# Engine categories with their own effects in the averages (nonmedicinal_average is derived from the first three)
AVERAGED_CATEGORIES = ("thermal", "mechanical", "freshwater", "hydrogen_peroxide", "medicinal", "feed", "unresolved")


def iso_monday(year, week):
    """Monday of each ISO year and week."""
    return pd.to_datetime(year.astype(str) + "-W" + week.astype(str).str.zfill(2) + "-1", format="%G-W%V-%u")


def weekly_lice():
    """The BarentsWatch weekly lice reports of all years, one row per site and week."""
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


def site_capacity():
    """Licensed capacity (MTB, tonnes) per site from the aquaculture register."""
    register = json.loads((RAW / "akvakulturregisteret.geojson").read_text(encoding="utf-8"))
    return pd.Series({f["properties"]["loknr"]: f["properties"]["kapasitet_lok"] for f in register["features"]
                      if f["properties"].get("kapasitet_unittype") == "TN" and f["properties"].get("kapasitet_lok")})


def holder_cut_capacity():
    """Capacity cut by the traffic-light system (t) of each site's largest licence holder in its area.

    produksjonsområdeforskriften § 14: capacity cut under § 9 belongs to each licence and may be used,
    within the biomass cap the licence belongs to, in closed units meeting § 15. The cut of a licence is
    its original minus its current capacity in the register (capacity.accumulated - capacity.current).
    A holder's cut capacity in an area is the sum over its commercial grow-out licences there; a site's
    value is that of the largest of the holders with a licence connected to it (one legal entity: joint
    biomass caps between companies are not counted). Areas never cut (all but 3-5) have none.
    """
    cut, sites = holder_cuts()
    return {(site, area): max(cut[h] for h in hs if h[0] == area)
            for site, hs in sites.items() for area in {h[0] for h in hs}}


def holder_cuts():
    """({(area, holder): cut capacity t}, {site: {(area, holder)}}) from the licence register: commercial
    grow-out licences, cut = original minus current capacity, sites by active licence connections."""
    cut, sites = {}, {}
    for path in sorted((RAW / "fiskeridir_licences").glob("po*_*.json")):
        if path.name.endswith(".meta.json"):
            continue
        area = int(path.name[2:].split("_")[0])
        for x in json.loads(path.read_text(encoding="utf-8")):
            if x["type"]["tag"] != "KOMM-MATF" or x["capacity"]["type"] != "MTK":
                continue
            holder = (area, x["openLegalEntityNr"])
            cut[holder] = cut.get(holder, 0.0) + max(0.0, x["capacity"]["accumulated"] - x["capacity"]["current"])
            for c in x["connections"]:
                if c.get("active"):
                    sites.setdefault(int(c["siteNr"]), set()).add(holder)
    return cut, sites


def positions_per_tonne(nytek, mtb):
    """Positions per tonne of MTB at the NYTEK sites with an MTB: median and quartiles, and the median
    relative error of the estimate round(MTB x median) against the NYTEK count at those sites."""
    both = nytek.index.intersection(mtb.index)
    ratio = nytek[both] / mtb[both]
    median = float(ratio.median())
    estimate = (mtb[both] * median).round().clip(lower=1)
    error = float(((estimate - nytek[both]).abs() / nytek[both]).median())
    return dict(median=median, q25=float(ratio.quantile(.25)), q75=float(ratio.quantile(.75)), median_error=error)


def site_positions(sites, treatments):
    """(positions, source, positions per tonne MTB) per site: NYTEK, else estimated from MTB.

    The estimate is MTB x the median positions per tonne of MTB at NYTEK sites, rounded, and at
    least the largest number of cages the site has reported treated. Sites with neither have no
    positions; their 'k cages' records then count as 'parts of the site'.
    """
    nytek, mtb = production_units(), site_capacity()
    per_tonne = positions_per_tonne(nytek, mtb)["median"]
    reported = treatments.loc[treatments["Antall merder"].gt(0)].groupby("Lokalitetsnummer")["Antall merder"].max()
    rows = {}
    for site in sites:
        if site in nytek.index:
            rows[site] = (int(nytek[site]), "nytek")
        elif site in mtb.index:
            rows[site] = (max(round(mtb[site] * per_tonne), int(reported.get(site, 0)), 1), "mtb_estimate")
        else:
            rows[site] = (float("nan"), "unknown")
    return pd.DataFrame.from_dict(rows, orient="index", columns=["site_cages", "site_cages_source"]), per_tonne


def preventlice_depth(site):
    """Deepest depth in the site's PreventLice profile (NaN without a profile file)."""
    path = PREVENTLICE / f"site_{site}_raw.csv"
    return pd.read_csv(path, usecols=["depth"]).depth.max() if path.exists() else float("nan")


def method_effects(name, cfg):
    """(fasting days, TGC change, seven-day excess mortality) of one category; baths fast as baths.

    'unresolved' is a bath whose product is not identified: bath fasting, the bath (medicinal)
    growth loss and no treatment mortality, as in the engine (treatments.treatment_events).
    """
    if name == "unresolved":
        return (cfg.fasting_days_bath, cfg.delta_tgc_bath, 0.0)
    fasting = cfg.fasting_days_bath if name in ("hydrogen_peroxide", "medicinal") else getattr(cfg, f"fasting_days_{name}")
    return (fasting, getattr(cfg, f"delta_tgc_{name}"),
            -math.expm1(-cfg.treatment_mortality_days * getattr(cfg, f"mortality_daily_{name}")))


def record_categories(t, cfg):
    """The engine's category of each treatment record (treatments.treatment_events on its site-week).

    Records are grouped by site and ISO week as in weekly_treatments, so a bath takes its product's
    category only in a week with one bath, no in-feed treatment and one kind of product; other baths
    ('Annet virkestoff', no product, several baths or products, a bath with in-feed) are 'unresolved'.
    A record without a type takes its action ('ikke-medikamentell' -> nonmedicinal_average). Records
    whose method the engine does not recognise get NaN (no effect in the engine).
    """
    method = t["Type behandling"].fillna(t.Tiltak)
    product = t.Virkestoff.fillna("")
    category = pd.Series(float("nan"), index=t.index, dtype=object)
    for _, g in t.groupby(["Lokalitetsnummer", "År", "Uke"], sort=False):
        row = pd.Series({"intervention_count": len(g), "intervention_methods": " | ".join(method[g.index]),
                         "intervention_products": " | ".join(x for x in product[g.index] if x),
                         "intervention_notes": ""})
        events = treatment_events(row, cfg)
        category[g.index] = [e["category"] if e["method"] != "other" else float("nan") for e in events]
    return category


def average(weights, effects, cfg):
    """Weighted average of category effects, with the normalised weights."""
    weights = weights / weights.sum()
    fasting, delta, p = (float(sum(w * effects[k][i] for k, w in weights.items())) for i in range(3))
    return dict(fasting_days=fasting, delta_tgc=delta, mortality_7d=p,
                mortality_daily=-math.log1p(-p) / cfg.treatment_mortality_days,
                weights={k: round(float(w), 6) for k, w in weights.items()})


def treatment_averages(cfg=None):
    """Averages of the 2024-25 treatment records, used where a record lacks detail.

    - partial_site_coverage: mean share of the site's NYTEK positions treated when only part of
      the site was treated (fills 'deler av lokaliteten' without a cage count, i.e. before 2024).
    - nonmedicinal_average: a non-medicinal treatment of unknown method ('ikke-medikamentell'
      before 2024, 'annen behandling'), the average of the known non-medicinal methods by number
      of records.
    - national_average: the average reported treatment of any kind, weighted by coverage, for the
      break-even schedules; its coverage is the mean coverage of the records.
    Records are classified with the engine's rule (record_categories). Effects per category are the
    model's (Walde et al. 2023, Table 2): fasting days, TGC change and seven-day excess mortality; an
    unresolved bath has bath fasting, the medicinal growth loss and no mortality. Weights by category
    are kept so economics can price the averages (in-feed and unresolved at the medicinal price).
    """
    cfg = cfg or ModelConfig()
    t = pd.concat(pd.read_csv(RAW / f"barentswatch_treatments_{y}.csv", encoding="utf-8-sig")
                  for y in DETAILED_YEARS).drop_duplicates().reset_index(drop=True)
    units = t.Lokalitetsnummer.map(production_units())
    share = (t["Antall merder"] / units).clip(upper=1)
    partial = t.Omfang.eq("deler av lokaliteten")
    partial_coverage = float(share[partial & share.gt(0)].mean())

    category = record_categories(t, cfg)

    effects = {name: method_effects(name, cfg) for name in AVERAGED_CATEGORIES}
    known = category[category.isin(KNOWN_NONMEDICINAL.values())]
    nonmedicinal = average(known.value_counts().astype(float), effects, cfg)
    nonmedicinal["freshwater_share"] = nonmedicinal["weights"].get("freshwater", 0.0)
    effects["nonmedicinal_average"] = (nonmedicinal["fasting_days"], nonmedicinal["delta_tgc"], nonmedicinal["mortality_7d"])
    coverage = pd.Series(1.0, index=t.index).where(t.Omfang.eq("hele lokaliteten"), share)
    coverage[partial & coverage.isna()] = partial_coverage
    known_scope = coverage.notna() & coverage.gt(0) & category.notna()
    q, c = coverage[known_scope], category[known_scope]
    national = average(q.groupby(c).sum(), effects, cfg)
    national["coverage"] = float(q.mean())
    # Freshwater part of the average, weighted as its effects (incl. the freshwater part of unknown methods)
    national["freshwater_share"] = (national["weights"].get("freshwater", 0.0)
                                    + national["weights"].get("nonmedicinal_average", 0.0) * nonmedicinal["freshwater_share"])
    return dict(source="BarentsWatch treatment records 2024-25 (stage1/data/raw), exact duplicates dropped; "
                       "cage shares out of NYTEK production-unit positions", records=int(len(t)),
                partial_site_coverage=partial_coverage, nonmedicinal_average=nonmedicinal,
                national_average=national)


def main(cache=None, download=False, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    averages = treatment_averages()
    (out / "treatment_averages.json").write_text(json.dumps(averages, indent=2), encoding="utf-8")
    population = pd.read_csv(ROOT / "stage1/simple/site_year.csv")
    conventional = set(population.loc[population.conventional, "site_nr"])
    records = pd.concat(pd.read_csv(RAW / f"barentswatch_treatments_{y}.csv", encoding="utf-8-sig") for y in DETAILED_YEARS)
    positions, per_tonne = site_positions(sorted(conventional), records)
    capacity = site_capacity()  # licensed site capacity (MTB, t); the site limit in the cohort's capacity check
    holder_cut = holder_cut_capacity()  # cut capacity usable in closed units (red-area rule), by (site, area)
    weeks = weekly_lice().merge(weekly_treatments(), on=["locality_id", "year", "week"], how="left")
    weeks["intervention_count"] = weeks.intervention_count.fillna(0).astype(int)
    weeks = weeks[weeks.locality_id.isin(conventional)].sort_values(["locality_id", "year", "week"])
    columns = ["locality_id", "locality_name", "production_area_code", "year", "week", "week_label",
               "adult_female_lice", "temperature_celsius", "is_fallow", "intervention_count",
               "intervention_action_types", "intervention_methods", "intervention_products", "intervention_notes"]
    path = out / "site_weeks.csv"
    weeks[columns].to_csv(path, sep=";", index=False)

    cycles, counts = [], dict(conventional_sites=weeks.locality_id.nunique())
    for site, g in weeks.groupby("locality_id"):
        c = detect_cycles(load_site_data(path, site))
        c = c[c.complete_cycle & c.cycle_start.ge(FIRST_STOCKING)]
        for r in c.itertuples():
            cycles.append(dict(locality_id=site, locality_name=g.locality_name.iloc[-1],
                               production_area_code=int(g.production_area_code.dropna().iloc[-1]),
                               site_cages=positions.site_cages[site],
                               site_cages_source=positions.site_cages_source[site],
                               site_mtb_t=capacity.get(site, float("nan")), stocked=r.cycle_start.date(),
                               last_active_week=r.cycle_last_active_week.date(),
                               observed_fallow_start=r.observed_fallow_start.date(),
                               active_weeks=int(r.active_weeks_observed)))
    cycles = pd.DataFrame(cycles)
    cycles["holder_cut_capacity_t"] = [holder_cut.get((s, a), 0.0)
                                       for s, a in zip(cycles.locality_id, cycles.production_area_code)]
    cycles = cycles[cycles.active_weeks.ge(MIN_CYCLE_WEEKS)]
    counts["complete_cycles_from_2020"] = len(cycles)
    ensure(cycles.locality_id, cache=cache, download=download)  # PreventLice files for the candidate sites
    cycles["preventlice_max_depth_m"] = cycles.locality_id.map(preventlice_depth)
    counts["with_preventlice_file"] = int(cycles.preventlice_max_depth_m.notna().sum())
    cycles = cycles[cycles.preventlice_max_depth_m.ge(MIN_DEPTH_M)]
    counts["with_profile_to_35m"] = len(cycles)
    cycles.sort_values(["production_area_code", "locality_id", "stocked"]).to_csv(out / "cycles.csv", index=False)
    print(" -> ".join(f"{k}: {v}" for k, v in counts.items()))
    print(f"Selected cycles: {len(cycles)} at {cycles.locality_id.nunique()} sites; positions per 1,000 t MTB "
          f"{1000 * per_tonne:.2f}; position source: {cycles.drop_duplicates('locality_id').site_cages_source.value_counts().to_dict()}")
    print(cycles.groupby("production_area_code").size().to_string())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build site inputs from BarentsWatch, NYTEK and PreventLice.")
    parser.add_argument("--preventlice-cache", help="folder with PreventLice site files fetched earlier")
    parser.add_argument("--download", action="store_true", help="download PreventLice files missing from the cache")
    parser.add_argument("--out", type=Path, default=OUT, help="output folder (default data/sites)")
    args = parser.parse_args()
    main(args.preventlice_cache, args.download, args.out)
