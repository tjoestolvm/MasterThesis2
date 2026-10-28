"""
Builds the dataset for the regression in Chapter 5: one row per site and year, 2021-2025.

Input files (downloaded earlier, in stage1/data/):
  raw/akvakulturregisteret.geojson         aquaculture register, active sites
  raw/akvakulturregisteret_slettede.json   aquaculture register, withdrawn sites
  raw/barentswatch_lice_YYYY.csv           weekly lice reports
  raw/barentswatch_treatments_YYYY.csv     weekly treatment reports
  interim/norkyst/*.parquet                NorKyst-800 ocean model at each site (one day per week)
  processed/nonconventional_sites.csv      sites that do not use open-net cages (evidence list)

Output: stage1/simple/site_year.csv

Run from the stage1 folder:  python simple/prepare_data.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data")
YEARS = range(2021, 2026)

# ---------------------------------------------------------------------------
# 1. Aquaculture register: which sites were salmon grow-out sites in each year?
# ---------------------------------------------------------------------------
def read_layer(path):
    features = json.load(open(path, encoding="utf-8"))["features"]
    df = pd.DataFrame([f["properties"] for f in features])
    df["lon"] = [f["geometry"]["coordinates"][0] if f["geometry"] else np.nan for f in features]
    df["lat"] = [f["geometry"]["coordinates"][1] if f["geometry"] else np.nan for f in features]
    # the withdrawn layer uses other column names for the same fields
    df = df.rename(columns={"loknr": "site_nr", "vannmiljø": "vannmiljo", "formaal_siste": "til_formaal",
                            "arter_siste": "til_arter", "produksjonsform_siste": "til_produksjonsform"})
    if "trukket_dato" not in df:
        df["trukket_dato"] = np.nan  # active sites have not been withdrawn
    return df[["site_nr", "plassering", "vannmiljo", "til_formaal", "til_arter", "til_produksjonsform",
               "klareringsdato", "trukket_dato", "lat", "lon"]]


reg = pd.concat([read_layer(DATA / "raw/akvakulturregisteret.geojson"),
                 read_layer(DATA / "raw/akvakulturregisteret_slettede.json")], ignore_index=True)
reg["site_nr"] = reg["site_nr"].astype(int)
for c in ["klareringsdato", "trukket_dato"]:  # dates are milliseconds since 1970 (UTC)
    reg[c] = pd.to_datetime(reg[c], unit="ms", utc=True).dt.tz_convert("Europe/Oslo").dt.tz_localize(None).dt.normalize()

purpose = reg["til_formaal"].fillna("")
salmon_growout = (reg["plassering"].isin(["SJØ", "HAV"]) & reg["vannmiljo"].isin(["SALTVANN", "SALT"])
                  & purpose.str.contains("KOMMERSIELL") & reg["til_arter"].fillna("").str.contains("Laks")
                  & reg["til_produksjonsform"].fillna("").str.contains("Matfisk"))
harvest_cage = purpose.apply(lambda s: "SLAKTEMERD" in [t.strip() for t in s.split(",")])

site_years = []
for year in YEARS:
    registered = (reg["klareringsdato"] <= f"{year}-12-31") & (
        reg["trukket_dato"].isna() | (reg["trukket_dato"] >= f"{year}-01-01"))
    site_years.append(reg[registered & salmon_growout].assign(year=year,
                      population=lambda d: ~harvest_cage[d.index]))
sy = pd.concat(site_years)  # 'population' = in the study population; all rows count as neighbours

# ---------------------------------------------------------------------------
# 2. Lice and treatment reports: count weeks per site and year
# ---------------------------------------------------------------------------
lice = pd.concat(pd.read_csv(DATA / f"raw/barentswatch_lice_{y}.csv", encoding="utf-8-sig", low_memory=False) for y in YEARS)
lice = lice.rename(columns={"Lokalitetsnummer": "site_nr", "År": "year", "Uke": "week"})
lice["fish"] = lice["Trolig uten fisk"] == "Nei"         # BarentsWatch: fish present this week
lice["counted"] = lice["Har telt lakselus"] == "Ja"      # lice were counted this week

treat = pd.concat(pd.read_csv(DATA / f"raw/barentswatch_treatments_{y}.csv", encoding="utf-8-sig") for y in YEARS)
treat = treat.rename(columns={"Lokalitetsnummer": "site_nr", "År": "year", "Uke": "week"})
treat_weeks = treat[["site_nr", "year", "week"]].drop_duplicates().assign(treated=True)
# weeks where every treatment is 'annen behandling' (other treatment), used in a robustness check
other_only = (treat.assign(other=treat["Type behandling"].eq("annen behandling"))
                   .groupby(["site_nr", "year", "week"])["other"].all().rename("other_only").reset_index())
# weeks with a handling or bath treatment (thermal, mechanical, freshwater, bath), as in the cost model's
# break-even analysis; the method is reported from 2024 only
HANDLING = ["termisk behandling", "mekanisk behandling", "ferskvannsbehandling", "badebehandling"]
handling = (treat.assign(handling=treat["Type behandling"].isin(HANDLING))
                 .groupby(["site_nr", "year", "week"])["handling"].any().reset_index())

week = (lice.merge(treat_weeks, on=["site_nr", "year", "week"], how="left")
            .merge(other_only, on=["site_nr", "year", "week"], how="left")
            .merge(handling, on=["site_nr", "year", "week"], how="left"))
week["treated"] = week["treated"].eq(True) & week["fish"]  # count treatments only in weeks with fish
week["other_only"] = week["other_only"].eq(True) & week["treated"]
week["handling"] = week["handling"].eq(True) & week["treated"]
week["af_counted"] = week["Voksne hunnlus"].where(week["counted"])

outcomes = week.groupby(["site_nr", "year"]).agg(
    weeks_with_fish=("fish", "sum"),
    treat_weeks=("treated", "sum"),
    treat_weeks_other_only=("other_only", "sum"),
    treat_weeks_handling=("handling", "sum"),
    weeks_counted=("counted", "sum"),
    lice_mean=("af_counted", "mean")).reset_index()
outcomes.loc[outcomes.year < 2024, "treat_weeks_handling"] = np.nan  # method not reported before 2024

# ---------------------------------------------------------------------------
# 3. Coordinates and neighbour density
# ---------------------------------------------------------------------------
bw_pos = lice.groupby("site_nr")[["Lat", "Lon"]].median().rename(columns={"Lat": "lat", "Lon": "lon"})
pos = reg.dropna(subset=["lat"]).drop_duplicates("site_nr").set_index("site_nr")[["lat", "lon"]]
pos = pd.concat([pos, bw_pos[~bw_pos.index.isin(pos.index)]])  # register first, BarentsWatch if missing


def km(lat1, lon1, lat2, lon2):
    """Straight-line (great-circle) distance in km."""
    p1, p2, dlat, dlon = map(np.radians, [lat1, lat2, lat2 - lat1, lon2 - lon1])
    a = np.sin(dlat / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlon / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


has_fish = set(zip(lice.loc[lice["fish"], "site_nr"], lice.loc[lice["fish"], "year"]))
sy = sy.drop(columns=["lat", "lon"]).join(pos, on="site_nr")
density = {}
for year, g in sy.dropna(subset=["lat"]).groupby("year"):
    nb = g[[(s, year) in has_fish for s in g["site_nr"]]]  # neighbours: farms holding fish that year
    for s in g.loc[g["population"], "site_nr"]:
        o = nb[nb["site_nr"] != s]
        d = km(pos.loc[s, "lat"], pos.loc[s, "lon"], o["lat"].to_numpy(), o["lon"].to_numpy())
        density[(s, year)] = np.exp(-0.618 * d ** 0.568).sum()  # Aldrin et al. (2013) distance weight

# ---------------------------------------------------------------------------
# 4. NorKyst-800: temperature, salinity (3 m, weeks 1-40 of each year) and current (2021-2024)
# ---------------------------------------------------------------------------
nk = pd.concat(pd.read_parquet(f) for f in sorted((DATA / "interim/norkyst").glob("*.parquet")))
nk = nk[nk["depth_m"] == 3]
daily = nk.groupby(["site_nr", "date", "iso_year", "iso_week"])[["temp_c", "sal_psu", "speed_ms"]].mean().reset_index()
temp_sal = (daily[daily["iso_week"] <= 40].groupby(["site_nr", "iso_year"])[["temp_c", "sal_psu"]].mean()
            .reset_index().rename(columns={"iso_year": "year", "temp_c": "temp", "sal_psu": "sal"}))
current = daily[daily["iso_year"] <= 2024].groupby("site_nr")["speed_ms"].mean().rename("current")

# ---------------------------------------------------------------------------
# 5. Put it together: the study population, one row per site and year
# ---------------------------------------------------------------------------
noncon = pd.read_csv(DATA / "processed/nonconventional_sites.csv", encoding="utf-8-sig")
noncon = set(noncon.loc[noncon["excluded"], "site_nr"])

d = sy.loc[sy["population"], ["site_nr", "year", "lat", "lon"]]
d = (d.merge(outcomes, on=["site_nr", "year"], how="left")
      .merge(temp_sal, on=["site_nr", "year"], how="left")
      .join(current, on="site_nr"))
d["nbr_density"] = [density.get((s, y), np.nan) for s, y in zip(d["site_nr"], d["year"])]
d["weeks_with_fish"] = d["weeks_with_fish"].fillna(0)
d["conventional"] = ~d["site_nr"].isin(noncon)
d["cell"] = (np.floor(d["lat"] / 0.5).astype(int).astype(str) + "_"
             + np.floor(d["lon"] / 1.0).astype(int).astype(str))  # 0.5 deg x 1 deg cells for clustering

print("site-years in the population:", len(d), "| sites:", d["site_nr"].nunique())
s = d[d["weeks_with_fish"] > 0]
print("  with fish reported:", len(s), "| sites:", s["site_nr"].nunique())
s = s.dropna(subset=["temp", "sal", "current", "nbr_density"])
print("  with all characteristics:", len(s), "| sites:", s["site_nr"].nunique())
s = s[s["conventional"]]
print("  conventional only:", len(s), "| sites:", s["site_nr"].nunique())
d.to_csv("simple/site_year.csv", index=False)
