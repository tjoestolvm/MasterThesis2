"""
Neighbour density counting only farms that held fish in the year.

site_geography.py counts every registered locality as a neighbour, but 14% of
registered locality-years held no fish. An empty farm spreads no lice, so the
revised model counts a neighbour only if BarentsWatch reports fish present at it
in at least one week of the year ('Trolig uten fisk' = 'Nei'). Distance weighting
is unchanged: exp(-0.618 d^0.568), d in km (Aldrin et al. 2013). Localities
excluded from estimation as non-conventional remain neighbours: their fish host lice.

Writes:
    data/processed/active_neighbours.csv   site_nr, iso_year, n_active_universe, nbr_kernel_active
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.build.site_geography import (FRAME, KERNEL_A, KERNEL_B, RAW, canonical_coordinates,
                                      haversine_km)
from src.fetch.barentswatch import FROM_YEAR, TO_YEAR

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed" / "active_neighbours.csv"


def fish_present() -> set[tuple[int, int]]:
    """(site_nr, year) with fish reported in at least one week."""
    parts = []
    for f in sorted(RAW.glob("barentswatch_lice_*.csv")):
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=["År", "Lokalitetsnummer", "Trolig uten fisk"])
        parts.append(d[d["Trolig uten fisk"].astype(str).str.strip().eq("Nei")])
    d = pd.concat(parts)
    return set(zip(d["Lokalitetsnummer"].astype(int), d["År"].astype(int)))


def main() -> None:
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    frame["site_nr"] = frame["site_nr"].astype("Int64")
    coords = canonical_coordinates(frame)
    frame = frame.drop(columns=["lat", "lon"]).merge(coords[["site_nr", "lat", "lon"]], on="site_nr", how="left")
    active = fish_present()

    rows = []
    for year in range(FROM_YEAR, TO_YEAR + 1):
        fy = frame[frame["year"] == year]
        focal = fy[fy["in_rq1_population"]].dropna(subset=["lat", "lon"])
        univ = fy[fy["registered_in_year"] & fy["is_sea"] & fy["is_commercial"]
                  & fy["is_matfisk"] & fy["permitted_for_salmon"]].dropna(subset=["lat", "lon"])
        univ = univ[[(int(s), year) in active for s in univ["site_nr"]]]
        ulat, ulon, unr = univ["lat"].to_numpy(float), univ["lon"].to_numpy(float), univ["site_nr"].to_numpy()
        for r in focal.itertuples(index=False):
            other = unr != r.site_nr
            d = haversine_km(r.lat, r.lon, ulat[other], ulon[other])
            rows.append(dict(site_nr=r.site_nr, iso_year=year, n_active_universe=int(other.sum()),
                             nbr_kernel_active=float(np.exp(-KERNEL_A * d ** KERNEL_B).sum())))
        print(f"  {year}: {len(focal)} focal localities, {len(univ)} active neighbours in the universe")
    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(out)} locality-years); "
          f"kernel median {out['nbr_kernel_active'].median():.3f}")


if __name__ == "__main__":
    main()
