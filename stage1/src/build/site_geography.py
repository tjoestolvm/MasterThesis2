"""
Neighbour geography per locality-year, from geometry alone.

Replaces `src/build/site_distances.py`, which is kept intact in the legacy
group. Three things are different and each was a defect there:

1. **The driving set is the RQ1 population, not `nytek_sites.csv`.** The old
   module's docstring claimed full-population coverage but `main()` read the
   NYTEK list, so it produced one row per NYTEK site -- about half the
   population.

2. **The neighbour universe is time-varying and filtered.** The old module
   compared against every row of the register, including land-based,
   shellfish and non-salmon localities, using a single 2026 snapshot. A
   snapshot misstates the 2021 configuration badly: rebuilding the universe
   without post-2021 clearances changes the nearest-neighbour distance for
   roughly 11% of localities, mean change 2.25 km against a median distance
   of about 3 km. Here the universe for year Y is the set of marine
   commercial salmon `Matfisk` localities registered in Y, taken from
   `klareringsdato` and `trukket_dato`, which is possible only because
   registry layer 1 is now fetched with geometry.

3. **No capacity weighting.** Present-day MTB is a 2026 snapshot and cannot
   be applied retrospectively, so the primary neighbour terms are pure
   geometry: distance, count and a distance kernel. Capacity-weighted
   variants are not built here.

Coordinates: registry `lat`/`lon` where present, else the modal BarentsWatch
position, with `coord_source` recorded per locality. The two agree to a
median of 0.000 km and p95 of 0.186 km where both exist, with one locality
disagreeing by more than 1 km, which is flagged rather than repaired.

Writes:
    data/processed/site_geography.csv   one row per locality-year
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
FRAME = PROC / "population_frame.csv"
RAW = ROOT / "data" / "raw"
OUT = PROC / "site_geography.csv"

EARTH_R_KM = 6371.0088
# Distance kernel. Exponential-power form fitted to Norwegian farm-to-farm
# lice transmission data (Aldrin et al. 2013): half weight at roughly 1.2 km,
# about 10% at 10 km, about 1.4% at 30 km.
KERNEL_A, KERNEL_B = 0.618, 0.568
RADII_KM = (5, 10, 20, 30)
COORD_DISAGREE_KM = 1.0


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance, vectorised over the second argument.

    Great-circle, not seaway: two farms 3 km apart across a headland are
    hydrodynamically far less connected than this implies, and the published
    transmission kernels are defined on seaway distance. Recorded as a stated
    limitation rather than silently accepted.
    """
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_R_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def canonical_coordinates(frame: pd.DataFrame) -> pd.DataFrame:
    """One position per locality, registry first, BarentsWatch as fallback."""
    reg = (frame.dropna(subset=["lat", "lon"])
                .drop_duplicates("site_nr")[["site_nr", "lat", "lon"]]
                .assign(coord_source="registry"))

    # BarentsWatch fallback and cross-check. The panel does not carry
    # coordinates, so read them from the raw lice export.
    parts = []
    for f in sorted(RAW.glob("barentswatch_lice_*.csv")):
        d = pd.read_csv(f, encoding="utf-8-sig",
                        usecols=["Lokalitetsnummer", "Lat", "Lon"])
        parts.append(d.rename(columns={"Lokalitetsnummer": "site_nr",
                                       "Lat": "lat", "Lon": "lon"}))
    bw = pd.DataFrame(columns=["site_nr", "lat", "lon", "coord_source"])
    if parts:
        p = pd.concat(parts, ignore_index=True).dropna()
        p["site_nr"] = p["site_nr"].astype("Int64")
        bw = (p.groupby("site_nr")[["lat", "lon"]].median().reset_index()
                .assign(coord_source="barentswatch"))

    out = pd.concat([reg, bw[~bw["site_nr"].isin(reg["site_nr"])]],
                    ignore_index=True)

    # QA: where both exist, how far apart are they?
    both = reg.merge(bw, on="site_nr", suffixes=("_reg", "_bw"))
    if len(both):
        d = haversine_km(both["lat_reg"], both["lon_reg"],
                         both["lat_bw"], both["lon_bw"])
        both = both.assign(coord_disagree_km=d)
        n_bad = int((d > COORD_DISAGREE_KM).sum())
        print(f"coordinate check: {len(both)} localities in both sources, "
              f"median {np.median(d):.3f} km, p95 {np.percentile(d, 95):.3f} km, "
              f"{n_bad} disagree by more than {COORD_DISAGREE_KM} km")
        out = out.merge(both[["site_nr", "coord_disagree_km"]],
                        on="site_nr", how="left")
    else:
        out["coord_disagree_km"] = np.nan
    return out


def main() -> None:
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    frame["site_nr"] = frame["site_nr"].astype("Int64")

    coords = canonical_coordinates(frame)
    print(f"canonical coordinates for {len(coords)} localities "
          f"({int((coords['coord_source'] == 'registry').sum())} registry, "
          f"{int((coords['coord_source'] == 'barentswatch').sum())} BarentsWatch)\n")

    # The frame carries its own lat/lon; drop them so the canonical merge is
    # the single source of position and `coord_source` travels with it.
    frame = frame.drop(columns=[c for c in ("lat", "lon") if c in frame.columns])

    rows = []
    for year in range(FROM_YEAR, TO_YEAR + 1):
        fy = frame[frame["year"] == year]

        # Focal set: the RQ1 population that year.
        focal = fy[fy["in_rq1_population"]].merge(coords, on="site_nr", how="left")
        # Neighbour universe: marine commercial salmon Matfisk localities
        # REGISTERED that year -- the same criteria, but without requiring
        # in_rq1_population, so withdrawn-layer localities count as neighbours
        # in the years they existed.
        univ = fy[fy["registered_in_year"] & fy["is_sea"] & fy["is_commercial"]
                  & fy["is_matfisk"] & fy["permitted_for_salmon"]]
        univ = univ.merge(coords, on="site_nr", how="left").dropna(subset=["lat", "lon"])

        ulat = univ["lat"].to_numpy(float)
        ulon = univ["lon"].to_numpy(float)
        unr = univ["site_nr"].to_numpy()

        for r in focal.itertuples(index=False):
            if pd.isna(r.lat) or pd.isna(r.lon):
                rows.append({"site_nr": r.site_nr, "iso_year": year})
                continue
            d = haversine_km(r.lat, r.lon, ulat, ulon)
            other = unr != r.site_nr          # exclude self by identity
            d = d[other]
            rec = {
                "site_nr": r.site_nr, "iso_year": year,
                "coord_source": r.coord_source,
                "coord_disagree_km": r.coord_disagree_km,
                "n_universe": int(other.sum()),
                "nn_dist_km": float(d.min()) if d.size else np.nan,
                "nbr_kernel": float(np.exp(-KERNEL_A * d ** KERNEL_B).sum())
                              if d.size else np.nan,
            }
            for rad in RADII_KM:
                rec[f"n_nbr_{rad}km"] = int((d <= rad).sum()) if d.size else 0
            rows.append(rec)

        print(f"  {year}: {len(focal)} focal localities, "
              f"{len(univ)} in the neighbour universe")

    g = pd.DataFrame(rows)
    g.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"\nWrote {OUT.relative_to(ROOT)} ({len(g)} locality-years)\n")

    ok = g.dropna(subset=["nn_dist_km"])
    print("nearest-neighbour distance (km):")
    print(ok["nn_dist_km"].describe(percentiles=[.1, .25, .5, .75, .9]).round(2).to_string())
    print("\nneighbour counts, median by radius:")
    for rad in RADII_KM:
        print(f"  within {rad:>2} km: {ok[f'n_nbr_{rad}km'].median():.0f} "
              f"(p90 {ok[f'n_nbr_{rad}km'].quantile(.9):.0f})")
    print(f"\nkernel: median {ok['nbr_kernel'].median():.3f}, "
          f"p10 {ok['nbr_kernel'].quantile(.1):.3f}, "
          f"p90 {ok['nbr_kernel'].quantile(.9):.3f}")

    print("\nhow much does the time-varying universe matter?")
    per_year = g.groupby("iso_year")["nn_dist_km"].median()
    print("  median nn distance by year:",
          {int(k): round(v, 3) for k, v in per_year.items()})
    w = g.pivot_table(index="site_nr", columns="iso_year", values="nn_dist_km")
    if {FROM_YEAR, TO_YEAR} <= set(w.columns):
        ch = (w[TO_YEAR] - w[FROM_YEAR]).dropna()
        print(f"  localities whose nn distance changes {FROM_YEAR}->{TO_YEAR}: "
              f"{int((ch.abs() > 0.01).sum())} of {len(ch)}, "
              f"mean absolute change {ch.abs().mean():.2f} km, "
              f"max {ch.abs().max():.2f} km")


if __name__ == "__main__":
    main()
