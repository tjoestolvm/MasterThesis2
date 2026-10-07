"""
NorKyst-800 temperature, salinity and current at every RQ1 locality, 2021-2025.

Replaces the NYTEK-driven `src/fetch/norkyst800.py` for RQ1 purposes. That
module stays intact in the legacy register: it was built for a different
question (a month-resolved 3 m vs 25 m temperature delta for one intake
technology, sampled 2019-2021) and its output feeds nothing in the rebuilt
pipeline. The grid projection and site lookup are imported from it rather than
duplicated.

Product (verified 2026-09-18 against the live THREDDS catalogue)
----------------------------------------------------------------
`fou-hi/norkyst800m-1h` -- MET Norway / IMR operational hourly archive, one
file per day, 24 hourly steps, 800 m polar-stereographic grid, 16 fixed z-levels.
Daily files per year inside the window: 2021 365, 2022 362, 2023 352, 2024 361,
2025 271, the last dated 2025-10-05. That last date is the end of ISO week 40,
which is why the approved common window is weeks 1-40: it is the widest window
every year covers completely. Nothing is imputed.

This is NOT `romshindcast/norkyst_v3`, a separate reprocessed hindcast whose
coverage could not be verified and which would end before the window closes.

Licence: CC BY 4.0 (MET Norway open data). Cite MET Norway / Havforskningsinstituttet.

Sampling scheme -- every choice has a stated reason
---------------------------------------------------
Dates: one day per ISO week -- the Wednesday -- for ISO weeks 1-52 of 2021-2024
  and weeks 1-40 of 2025. If the Wednesday file is missing from the archive, the
  nearest available day in the same ISO week is used and recorded. 248 dates.
  This is systematic weekly temporal sampling -- one day per week, eight 3-hourly
  readings on that day -- NOT continuous weekly coverage. Summaries built from it
  are summaries of the sampled days and must be described that way. 7-day spacing advances the M2 tidal phase by
  0.53 cycles and the spring-neap phase by 0.47 cycles per sample, so the series
  sweeps tidal phase rather than locking onto it.

Hours: every 3 hours, 00-21 UTC (8 per day). Fixed 6-hourly UTC sampling -- what
  the legacy fetcher used -- aliases the S2 tide, whose period is exactly 12.00 h:
  every sample then lands at the same S2 phase, the two velocity extremes, which
  biases mean *speed* upward. 3-hourly sampling covers the full S2 cycle, about
  two M2 cycles and the full diurnal heating cycle. It costs nothing extra: the
  bottleneck is request count, not bytes.

Depths: 3 m and 15 m (z-level indices 1 and 3). 3 m is the near-surface layer
  the cages occupy; 15 m gives the stratification contrast S15 - S3 that the
  biological review identified as the mechanism, not mean salinity alone.
  `--depth-set feasibility` extracts 25 m and 50 m instead (indices 4 and 5) for
  Phase 3, into data/interim/norkyst_feas/, with the same dates, hours and
  wet-cell rule, and also records the model bottom depth `h` at each resolved
  cell. The default is the RQ1 set; the RQ1 files are never written by the
  feasibility run.

Current speed: mean(|v|) from instantaneous hourly u, v -- never |mean(u, v)|.
  Norwegian coastal currents are tidally dominated and reverse about every six
  hours, so averaging the velocity vector first cancels most of the tidal flow.
  An earlier version of the legacy fetcher did that and put 63.5% of sites below
  the hypoxia threshold.

Spatial reads: the full 902 x 2602 domain costs about 27 s per variable. Sites
  are grouped into 5 tiles along the grid x-axis, each padded by 6 cells, which
  reads about a fifth of the domain in about 9 s per variable. Measured:
  per-request overhead dominates, so 5 tiles beat both 3 and 20.

Land and seafloor cells: a site whose own cell is masked at a given depth is
  resolved once, from the first file, to the nearest wet cell within 5 grid
  steps at that depth. The resolved cell and the search radius are recorded per
  site and depth; sites with no wet cell are left as NaN, never guessed.

Packing, checked per variable (they differ):
  temperature  int16, scale 0.01,  offset 0.0,  fill -32767
  salinity     int16, scale 0.001, offset 30.0, fill -32767
  u/v          float32,                         fill 1e37

Output
------
One parquet per sampled date under data/interim/norkyst/, so an interrupted run
loses at most one date and `--resume` skips everything already on disk.
Columns: site_nr, date, iso_year, iso_week, hour, depth_m, u, v, speed_ms,
temp_c, sal_psu. Plus data/interim/norkyst/_manifest.json recording product,
URL template, dates, hours, depths, tiles and git commit.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from pydap.client import open_url
from pydap.net import create_session

from src.fetch._provenance import _git_commit
from src.fetch.norkyst800 import GRID_PROJ4, site_grid_indices

ROOT = Path(__file__).resolve().parents[2]
FRAME = ROOT / "data" / "processed" / "population_frame.csv"
OUT_DIR = ROOT / "data" / "interim" / "norkyst"
MANIFEST = OUT_DIR / "_manifest.json"

CATALOG = "https://thredds.met.no/thredds/catalog/fou-hi/norkyst800m-1h/catalog.html"
URL_TEMPLATE = ("https://thredds.met.no/thredds/dodsC/fou-hi/norkyst800m-1h/"
                "NorKyst-800m_ZDEPTHS_his.an.{yyyymmdd}00.nc")
PRODUCT = "fou-hi/norkyst800m-1h (MET Norway / IMR NorKyst-800 operational hourly archive)"

YEARS_FULL = (2021, 2022, 2023, 2024)
YEAR_PARTIAL, PARTIAL_LAST_WEEK = 2025, 40
SAMPLE_WEEKDAY = 3                      # ISO Wednesday

DEPTH_SLICE = slice(1, 4, 2)            # z-levels [0,3,10,15,...] -> 3 m, 15 m
DEPTHS_M = (3.0, 15.0)

# Depth sets. "rq1" is the frozen RQ1 extraction above and stays the default,
# so a plain run reproduces the RQ1 inputs unchanged. "feasibility" is the
# Phase 3 extraction approved 2026-09-19 (z-levels 4 and 5 of
# [0,3,10,15,25,50,75,...] -> 25 m, 50 m), written to its own directory so it
# can never touch the RQ1 files. Same dates, hours, tiles and wet-cell rule.
DEPTH_SETS = {
    "rq1": dict(slice=slice(1, 4, 2), depths=(3.0, 15.0), out="norkyst"),
    "feasibility": dict(slice=slice(4, 6, 1), depths=(25.0, 50.0), out="norkyst_feas"),
}
HOUR_SLICE = slice(0, 24, 3)            # 00,03,...,21 UTC
HOURS = tuple(range(0, 24, 3))

N_TILES = 5
TILE_PAD = 6
MAX_WET_RADIUS = 5
RETRIES = 3

PACK = {
    "temperature": dict(scale=0.01, offset=0.0, fill=-32767),
    "salinity": dict(scale=0.001, offset=30.0, fill=-32767),
}
UV_FILL_TOL = 1e30


# ---------------------------------------------------------------------------
# date plan
# ---------------------------------------------------------------------------

def available_dates() -> set[date]:
    import re
    html = requests.get(CATALOG, timeout=120).text
    return {date(int(s[:4]), int(s[4:6]), int(s[6:8]))
            for s in set(re.findall(r"his\.an\.(\d{8})00\.nc", html))}


def plan_dates(avail: set[date]) -> list[tuple[date, int, int, bool]]:
    """(date, iso_year, iso_week, substituted) -- one per ISO week."""
    plan = []
    weeks = [(y, w) for y in YEARS_FULL for w in range(1, 53)]
    weeks += [(YEAR_PARTIAL, w) for w in range(1, PARTIAL_LAST_WEEK + 1)]
    for y, w in weeks:
        target = date.fromisocalendar(y, w, SAMPLE_WEEKDAY)
        if target in avail:
            plan.append((target, y, w, False))
            continue
        # nearest available day inside the same ISO week
        cands = [date.fromisocalendar(y, w, d) for d in range(1, 8)]
        cands = sorted((c for c in cands if c in avail),
                       key=lambda c: abs((c - target).days))
        if cands:
            plan.append((cands[0], y, w, True))
    return plan


# ---------------------------------------------------------------------------
# grid resolution
# ---------------------------------------------------------------------------

def load_sites() -> pd.DataFrame:
    f = pd.read_csv(FRAME, encoding="utf-8-sig")
    s = (f[f["in_rq1_population"]].drop_duplicates("site_nr")
          [["site_nr", "lat", "lon"]].dropna())
    return s.rename(columns={"lon": "lng"}).reset_index(drop=True)


def make_tiles(sites: pd.DataFrame, nx: int, ny: int) -> list[dict]:
    order = np.argsort(sites["gi"].to_numpy())
    tiles = []
    for idx in np.array_split(order, N_TILES):
        sub = sites.iloc[idx]
        tiles.append(dict(
            idx=idx,
            i0=max(0, int(sub["gi"].min()) - TILE_PAD),
            i1=min(nx, int(sub["gi"].max()) + TILE_PAD + 1),
            j0=max(0, int(sub["gj"].min()) - TILE_PAD),
            j1=min(ny, int(sub["gj"].max()) + TILE_PAD + 1),
        ))
    return tiles


def resolve_wet_cells(ds, sites: pd.DataFrame, tiles: list[dict]) -> pd.DataFrame:
    """Resolve each site to a wet cell at each depth, once, from one file."""
    out = []
    for ti, t in enumerate(tiles):
        # Slice time as 0:1 and drop the axis explicitly: pydap keeps a
        # length-1 axis for a scalar index, which silently shifts depth to axis 1.
        raw = np.asarray(ds["temperature"][0:1, DEPTH_SLICE,
                                           t["j0"]:t["j1"], t["i0"]:t["i1"]].data)[0]
        wet = raw != PACK["temperature"]["fill"]          # (depth, y, x)
        for k in t["idx"]:
            r = sites.iloc[k]
            lj, li = int(r["gj"]) - t["j0"], int(r["gi"]) - t["i0"]
            for di, dm in enumerate(DEPTHS_M):
                w = wet[di]
                found = None
                for rad in range(0, MAX_WET_RADIUS + 1):
                    a0, a1 = max(0, lj - rad), min(w.shape[0], lj + rad + 1)
                    b0, b1 = max(0, li - rad), min(w.shape[1], li + rad + 1)
                    win = w[a0:a1, b0:b1]
                    if win.any():
                        jj, ii = np.nonzero(win)
                        d2 = (jj + a0 - lj) ** 2 + (ii + b0 - li) ** 2
                        m = int(np.argmin(d2))
                        found = (int(jj[m] + a0), int(ii[m] + b0), rad)
                        break
                out.append(dict(site_nr=int(r["site_nr"]), depth_m=dm,
                                tile=ti,
                                lj=found[0] if found else -1,
                                li=found[1] if found else -1,
                                wet_radius=found[2] if found else -1))
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# extraction
# ---------------------------------------------------------------------------

def read_tile(ds, var: str, t: dict) -> np.ndarray:
    return np.asarray(ds[var][HOUR_SLICE, DEPTH_SLICE,
                              t["j0"]:t["j1"], t["i0"]:t["i1"]].data)


def extract_date(session, d: date, cells: pd.DataFrame,
                 tiles: list[dict]) -> pd.DataFrame:
    ds = open_url(URL_TEMPLATE.format(yyyymmdd=d.strftime("%Y%m%d")),
                  session=session, protocol="dap2")
    parts = []
    for ti, t in enumerate(tiles):
        c = cells[(cells["tile"] == ti) & (cells["lj"] >= 0)]
        if c.empty:
            continue
        u = read_tile(ds, "u_eastward", t).astype(np.float64)
        v = read_tile(ds, "v_northward", t).astype(np.float64)
        traw = read_tile(ds, "temperature", t)
        sraw = read_tile(ds, "salinity", t)

        di = np.array([DEPTHS_M.index(x) for x in c["depth_m"]])
        lj, li = c["lj"].to_numpy(), c["li"].to_numpy()
        for hi, hour in enumerate(HOURS):
            uu, vv = u[hi, di, lj, li], v[hi, di, lj, li]
            tt, ss = traw[hi, di, lj, li], sraw[hi, di, lj, li]
            bad_uv = (np.abs(uu) >= UV_FILL_TOL) | (np.abs(vv) >= UV_FILL_TOL)
            uu = np.where(bad_uv, np.nan, uu)
            vv = np.where(bad_uv, np.nan, vv)
            tc = np.where(tt == PACK["temperature"]["fill"], np.nan,
                          tt * PACK["temperature"]["scale"] + PACK["temperature"]["offset"])
            sp = np.where(ss == PACK["salinity"]["fill"], np.nan,
                          ss * PACK["salinity"]["scale"] + PACK["salinity"]["offset"])
            parts.append(pd.DataFrame({
                "site_nr": c["site_nr"].to_numpy(), "hour": hour,
                "depth_m": c["depth_m"].to_numpy(),
                "u": uu, "v": vv, "speed_ms": np.sqrt(uu ** 2 + vv ** 2),
                "temp_c": tc, "sal_psu": sp,
            }))
    df = pd.concat(parts, ignore_index=True)
    df["date"] = pd.Timestamp(d)
    iso = d.isocalendar()
    df["iso_year"], df["iso_week"] = iso[0], iso[1]
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resume", action="store_true",
                    help="skip dates already written to data/interim/norkyst/")
    ap.add_argument("--limit", type=int, default=None,
                    help="only process the first N planned dates (for testing)")
    ap.add_argument("--depth-set", choices=sorted(DEPTH_SETS), default="rq1",
                    help="rq1 (3 m, 15 m; the frozen RQ1 extraction) or "
                         "feasibility (25 m, 50 m; Phase 3, separate directory)")
    args = ap.parse_args()
    global DEPTH_SLICE, DEPTHS_M, OUT_DIR, MANIFEST
    cfg = DEPTH_SETS[args.depth_set]
    DEPTH_SLICE, DEPTHS_M = cfg["slice"], cfg["depths"]
    OUT_DIR = ROOT / "data" / "interim" / cfg["out"]
    MANIFEST = OUT_DIR / "_manifest.json"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Reading the live THREDDS catalogue to plan dates...")
    avail = available_dates()
    plan = plan_dates(avail)
    n_sub = sum(1 for p in plan if p[3])
    print(f"  {len(plan)} dates planned ({n_sub} substituted within their ISO week)")

    sites = load_sites()
    session = create_session()
    ds0 = open_url(URL_TEMPLATE.format(yyyymmdd=plan[0][0].strftime("%Y%m%d")),
                   session=session, protocol="dap2")
    X = np.asarray(ds0["X"][:].data)
    Y = np.asarray(ds0["Y"][:].data)
    zlev = np.asarray(ds0["depth"][:].data)[DEPTH_SLICE]
    if not np.allclose(zlev, DEPTHS_M):
        raise SystemExit(f"z-levels {zlev} do not match the requested depths {DEPTHS_M}")
    sites = site_grid_indices(sites, X, Y)
    tiles = make_tiles(sites, len(X), len(Y))
    cells = resolve_wet_cells(ds0, sites, tiles)
    if args.depth_set != "rq1":
        # model bottom depth at each resolved cell: whether the 800 m grid even
        # reaches the requested depth there (context only, never a site depth)
        h = np.asarray(ds0["h"][:].data)
        ok = cells["lj"] >= 0
        gj = np.where(ok, cells["lj"], 0) + [tiles[t]["j0"] for t in cells["tile"]]
        gi = np.where(ok, cells["li"], 0) + [tiles[t]["i0"] for t in cells["tile"]]
        cells["model_bottom_depth_m"] = np.where(ok, h[gj, gi], np.nan)
    cells.to_csv(OUT_DIR / "_site_cells.csv", index=False)

    unres = cells[cells["lj"] < 0]
    print(f"  {len(sites)} sites resolved onto the grid; "
          f"{len(unres)} site-depths have no wet cell within {MAX_WET_RADIUS} steps "
          f"(left NaN): {unres.groupby('depth_m').size().to_dict() or '{}'}")
    print(f"  sites nudged to a neighbouring wet cell: "
          f"{cells[cells['wet_radius'] > 0].groupby('depth_m').size().to_dict()}")

    MANIFEST.write_text(json.dumps({
        "product": PRODUCT, "url_template": URL_TEMPLATE, "licence": "CC BY 4.0",
        "catalog": CATALOG, "git_commit": _git_commit(),
        "depth_set": args.depth_set,
        "depths_m": DEPTHS_M, "hours_utc": HOURS, "n_tiles": N_TILES,
        "tile_pad": TILE_PAD, "max_wet_radius": MAX_WET_RADIUS,
        "sample_weekday_iso": SAMPLE_WEEKDAY,
        "dates": [dict(date=str(p[0]), iso_year=p[1], iso_week=p[2],
                       substituted=p[3]) for p in plan],
        "packing": PACK,
    }, indent=2), encoding="utf-8")

    todo = plan[:args.limit] if args.limit else plan
    if args.resume:
        todo = [p for p in todo
                if not (OUT_DIR / f"{p[0]:%Y%m%d}.parquet").exists()]
    print(f"\nExtracting {len(todo)} dates "
          f"({len(plan) - len(todo)} already on disk)\n")

    t0 = time.time()
    for n, (d, y, w, sub) in enumerate(todo, 1):
        for attempt in range(1, RETRIES + 1):
            try:
                df = extract_date(session, d, cells, tiles)
                df.to_parquet(OUT_DIR / f"{d:%Y%m%d}.parquet", index=False)
                break
            except Exception as e:                      # network or server hiccup
                if attempt == RETRIES:
                    print(f"  FAILED {d} after {RETRIES} attempts: "
                          f"{type(e).__name__}: {e} -- rerun with --resume")
                else:
                    time.sleep(10 * attempt)
                    session = create_session()
        el = time.time() - t0
        eta = el / n * (len(todo) - n)
        print(f"  [{n}/{len(todo)}] {d} (ISO {y}-W{w:02d}{', substituted' if sub else ''}) "
              f"{el / 60:.0f} min elapsed, ~{eta / 60:.0f} min left", flush=True)

    print(f"\nDone. {len(list(OUT_DIR.glob('2*.parquet')))} date files in "
          f"{OUT_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
