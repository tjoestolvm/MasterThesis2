"""
Per-site current speed from NorKyst-800m (MET Norway / Havforskningsinstituttet).

New source, found 2026-08-31 -- built to answer the question raised while
researching current-driven welfare/water-exchange mechanisms (see
02_beslutningslogg.md, 2026-08-31 entry): NYTEK23's own current fields
(`current_5m_50y`, `current_15m_50y`) are 50-year DESIGN EXTREMES (mooring
design values, same category as `hs_wind_50y`), not typical/operating
current. Checked empirically that day: 74.8% of real sites already exceed
the literature's 60 cm/s "restricts growth" threshold on the design value
alone, which cannot be true of typical conditions at commercially operating
sites. Any mechanism built on "how energetic is this site's flow, day to
day" (hypoxia risk, cage deformation, F(site) feasibility) needs a genuinely
different statistic -- this fetcher provides it.

**Correction, same day.** The first version of this fetcher used NorKyst's
daily-mean product (u_eastward/v_northward already averaged to one value per
day) and computed speed = |mean(u, v)| from that. Checked the result against
the literature's hypoxia thresholds and got 63.5% of all real sites below
5 cm/s ("imminent oxygenation issues") -- implausible for a functioning
industry. Norwegian coastal currents are tidally dominated (direction
reverses roughly every 6 hours), so averaging the *velocity vector* over a
full day cancels most of the tidal flow and leaves mostly the residual
drift: |mean(vector)| <= mean(|vector|), the same shape of bias as Jensen's
inequality with temperature and growth rate elsewhere in this project, just
showing up here as vector cancellation instead of a curved response
function. |mean(vector)| is not the statistic the literature's thresholds
describe (real, instantaneous flow exposure) -- mean(|vector|) is. Fixed by
switching to NorKyst's hourly archive (one file per day, 24 internal hourly
steps) and computing speed at each sampled hour *before* averaging.

NorKyst-800m is a ROMS ocean model run by MET Norway with IMR, 800 m
horizontal resolution, full Norwegian coast, CC-BY 3.0. Hourly archive:
one file per day (`.../fou-hi/norkyst800m-1h/NorKyst-800m_ZDEPTHS_his.an.
{YYYYMMDD}00.nc`), each holding 24 internal hourly steps, confirmed present
for essentially every day 2017-02-20 through 2025-10 (checked the actual
THREDDS catalog listing, not assumed).

Access pattern, found by direct testing, not assumed:
  - Striding across TIME within the old daily-mean *aggregated* dataset is
    unusably slow (~24 s for 100 points at one grid cell): each stride step
    touches a different underlying file in the server-side aggregation.
  - The per-day hourly files are not aggregated, so this problem doesn't
    apply to them: one file open covers all 24 internal hours. Pulling 4
    hours (a 6-hour stride) x 2 depths x full spatial domain from one file
    takes ~10 s. Nothing beyond the extracted per-site values is written to
    disk -- caching the ~75 MB-per-file-per-variable domain would bloat
    data/raw for no reproducibility benefit (the public THREDDS archive is
    itself the stable source, same trust assumption as every other API
    fetcher here).

Site grid lookup: exact, not nearest-lat/lon search. The grid's own
projection is given in its metadata (`projection_stere` attribute):
polar stereographic, +lat_0=90 +lat_ts=60 +lon_0=70 (NPS, ROMS convention).
Forward-projecting each site's lat/lon with pyproj and locating it on the
regular 800 m X/Y grid is exact and required no lat/lon nearest-neighbour
search over the 902x2602 grid at all. Verified against a known point
(Bergen, 60.39N 5.32E): resolved grid cell centre came back at
60.3955N 5.3102E, ~1 km off, consistent with 800 m grid spacing.

Depths: index 1 (3 m) and index 3 (15 m) of the model's 16 fixed z-levels
(0, 3, 10, 15, 25, 50, ...) -- same levels in both the daily and hourly
products, checked directly. 15 m is an exact match for NYTEK's own "15 m"
reference depth; 3 m is the closest available level to NYTEK's "5 m" --
labelled as 3 m throughout, not silently called "5 m".

Sampling: 36 dates (15th of each month, 2019-2021 -- seasonal + interannual
spread, safely inside the archive) x 4 hours per date (00/06/12/18 UTC,
a 6-hour stride through each day). 144 instantaneous speed samples per site
per depth. The within-day hour grid is fixed, but because the M2 tidal
period (~12.4 h) does not evenly divide 24 h, a fixed UTC hour lands at a
different point in the tidal cycle on each of the 36 dates -- the date
spread already does most of the work of decorrelating tidal phase, a 4-hour
grid is a reasonable enrichment on top of it rather than the sole source of
phase coverage.

Masked/land cells (_FillValue = 1e37, e.g. a site's nearest grid cell falls
on a dry or below-seafloor point) are resolved by searching outward in the
already-in-memory domain slice (no extra network cost) for the nearest wet
cell, up to a 5-cell radius; sites where no wet cell is found within that
radius are left as NaN and reported, not silently dropped or guessed.

**Extended 2026-08-31** to also pull temperature at depth -- the same
fetcher, same per-date file opens, one more variable read per file (no
extra file-open cost). Built to answer a real question about whether
depth-selective water intake (ScaleAQ's Vortex, real spec: pumps from
25-30 m depth specifically) gives a technology a real temperature
advantage/disadvantage over ambient, instead of leaving `delta_t_c` at the
placeholder 0 it's been at since the model's temp_control flag was added.
25 m is the closest real NorKyst z-level to Vortex's 25-30 m range (exact
match at the low end); 3 m is reused as the near-surface reference, on the
assumption it approximates what BarentsWatch's own "Sjøtemperatur" already
measures (the model's real, existing ambient-temperature source) closely
enough to serve as a like-for-like baseline for the delta, without
overwriting that real observational source with a model one.

`temperature` is packed Int16 (CF convention: real_value = raw*scale_factor
+ add_offset, checked directly -- pydap does NOT auto-unpack this, confirmed
by fetching one real point and getting back a raw integer, 1593, that only
makes sense as 15.93 C after applying scale_factor=0.01), with its own
_FillValue (-32767, different from the current variables' 1e37 -- checked
per-variable, not assumed shared).

Unlike current (pooled across all 36 dates into one statistic), temperature
is kept MONTH-resolved: the whole reason to model this is a seasonal
clipping effect Vortex's own marketing claims ("more stable temperature
conditions, helping to avoid high temperatures") -- pooling across seasons
into one annual delta would wash out exactly the effect being tested for,
the same class of mistake the daily-mean-current version made by pooling
across the tidal cycle.

Writes:
    data/processed/norkyst_current.csv   one row per site_nr:
        current_3m_mean/median/p10/p90_ms, current_15m_mean/median/p10/p90_ms
        (mean(|vector|) over the 144 hourly samples, not |mean(vector)|),
        n_samples, grid_dist_km (distance from site to resolved grid cell),
        wet_cell_search_radius (0 = exact cell, >0 = nudged, NaN = not found)
    data/processed/norkyst_temperature_depth.csv   one row per (site_nr, month):
        temp_3m_c, temp_25m_c, delta_25m_minus_3m_c, n_samples
    data/processed/norkyst_temperature_depth_national.csv   same, averaged
        across all resolved sites -- fallback for a site with no wet cell
"""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj
from pydap.client import open_url
from pydap.net import create_session

ROOT = Path(__file__).resolve().parents[2]
SITES_IN = ROOT / "data" / "processed" / "nytek_sites.csv"
OUT = ROOT / "data" / "processed" / "norkyst_current.csv"
OUT_TEMP = ROOT / "data" / "processed" / "norkyst_temperature_depth.csv"
OUT_TEMP_NATIONAL = ROOT / "data" / "processed" / "norkyst_temperature_depth_national.csv"

HOURLY_URL_TEMPLATE = (
    "https://thredds.met.no/thredds/dodsC/fou-hi/norkyst800m-1h/"
    "NorKyst-800m_ZDEPTHS_his.an.{yyyymmdd}00.nc"
)
GRID_PROJ4 = (
    "+proj=stere +lat_0=90 +lat_ts=60 +lon_0=70 +x_0=3192800 +y_0=1784000 "
    "+a=6378137 +b=6356752.3142 +units=m +no_defs +type=crs"
)
FILL_VALUE = 1e37
FILL_TOL = 1e30  # anything this large is treated as masked, not a real speed

# Depth levels: model's fixed z-levels are [0, 3, 10, 15, 25, 50, ...] (metres).
# Sliced together as depth[1:4:2] -> indices 1 (3 m) and 3 (15 m) in one request.
DEPTH_SLICE = slice(1, 4, 2)
DEPTH_LABELS = ["3m", "15m"]

# Temperature depths: index 1 (3 m, near-surface reference) and index 4
# (25 m, Vortex's real documented intake depth) -- depth[1:5:3] -> [1, 4].
TEMP_DEPTH_SLICE = slice(1, 5, 3)
TEMP_DEPTH_LABELS = ["3m", "25m"]
TEMP_FILL_RAW = -32767   # this variable's own _FillValue, checked directly -- different from u/v's 1e37
TEMP_SCALE = 0.01
TEMP_OFFSET = 0.0

# Hour-of-day sample: a 6-hour stride, sliced as time[0:24:6] -> 00/06/12/18 UTC.
HOUR_SLICE = slice(0, 24, 6)
N_HOURS = 4

# 15th of each month, 2019-2021: seasonal + interannual spread, safely
# inside the archive (2017-02 to 2025-10, confirmed against the live catalog).
SAMPLE_DATES = [
    date(y, m, 15) for y in (2019, 2020, 2021) for m in range(1, 13)
]

MAX_WET_SEARCH_RADIUS = 5


def load_sites() -> pd.DataFrame:
    df = pd.read_csv(SITES_IN, usecols=["site_nr", "lat", "lng"])
    df = df.dropna(subset=["lat", "lng"]).drop_duplicates(subset="site_nr")
    return df.reset_index(drop=True)


def site_grid_indices(sites: pd.DataFrame, X: np.ndarray, Y: np.ndarray) -> pd.DataFrame:
    """Exact forward-projection lookup, not a lat/lon nearest search."""
    proj = pyproj.Proj(GRID_PROJ4)
    x, y = proj(sites["lng"].to_numpy(), sites["lat"].to_numpy())
    i = np.clip(np.searchsorted(X, x), 0, len(X) - 1)
    j = np.clip(np.searchsorted(Y, y), 0, len(Y) - 1)
    # searchsorted gives the right-side insertion point; check the left
    # neighbour too and keep whichever grid line is actually closer.
    i_left = np.clip(i - 1, 0, len(X) - 1)
    j_left = np.clip(j - 1, 0, len(Y) - 1)
    i = np.where(np.abs(X[i_left] - x) < np.abs(X[i] - x), i_left, i)
    j = np.where(np.abs(Y[j_left] - y) < np.abs(Y[j] - y), j_left, j)
    grid_dist_km = np.sqrt((X[i] - x) ** 2 + (Y[j] - y) ** 2) / 1000.0
    out = sites.copy()
    out["gi"] = i
    out["gj"] = j
    out["grid_dist_km"] = grid_dist_km
    return out


def nearest_wet_value(field: np.ndarray, j: int, i: int, max_radius: int) -> tuple[float, int]:
    """field is a (Y, X) slice for one date/hour/depth."""
    v = field[j, i]
    if v < FILL_TOL:
        return float(v), 0
    ny, nx = field.shape
    for r in range(1, max_radius + 1):
        j0, j1 = max(0, j - r), min(ny, j + r + 1)
        i0, i1 = max(0, i - r), min(nx, i + r + 1)
        window = field[j0:j1, i0:i1]
        mask = window < FILL_TOL
        if mask.any():
            jj, ii = np.meshgrid(np.arange(j0, j1), np.arange(i0, i1), indexing="ij")
            dist2 = np.where(mask, (jj - j) ** 2 + (ii - i) ** 2, np.inf)
            best = np.unravel_index(np.argmin(dist2), dist2.shape)
            return float(window[best]), r
    return float("nan"), -1


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)

    sites = load_sites()
    print(f"Loaded {len(sites)} NYTEK sites with coordinates")

    session = create_session()
    first_url = HOURLY_URL_TEMPLATE.format(yyyymmdd=SAMPLE_DATES[0].strftime("%Y%m%d"))
    ds0 = open_url(first_url, session=session, protocol="dap2")
    X = np.asarray(ds0["X"][:].data)
    Y = np.asarray(ds0["Y"][:].data)
    print(f"Grid: X {X.shape}, Y {Y.shape}, spacing {X[1]-X[0]:.0f} m")

    sites = site_grid_indices(sites, X, Y)
    far = sites[sites["grid_dist_km"] > 1.0]
    if len(far):
        print(f"  {len(far)} sites resolve >1 km from their nearest grid line "
              f"(grid is nominally 800 m); largest: {far['grid_dist_km'].max():.2f} km")

    records: dict[tuple[int, str], list[float]] = {
        (site_nr, depth_label): [] for site_nr in sites["site_nr"] for depth_label in DEPTH_LABELS
    }
    # temperature kept MONTH-resolved, not pooled -- see module docstring
    temp_records: dict[tuple[int, str, int], list[float]] = {
        (site_nr, depth_label, month): []
        for site_nr in sites["site_nr"] for depth_label in TEMP_DEPTH_LABELS for month in range(1, 13)
    }
    wet_radius_max: dict[int, int] = {site_nr: 0 for site_nr in sites["site_nr"]}

    n_total = len(SAMPLE_DATES)
    t_start = time.time()
    for n_done, d in enumerate(SAMPLE_DATES, start=1):
        url = HOURLY_URL_TEMPLATE.format(yyyymmdd=d.strftime("%Y%m%d"))
        ds = open_url(url, session=session, protocol="dap2")
        # shape (N_HOURS, len(DEPTH_LABELS), Y, X)
        u = np.asarray(ds["u_eastward"][HOUR_SLICE, DEPTH_SLICE, :, :].data)
        v = np.asarray(ds["v_northward"][HOUR_SLICE, DEPTH_SLICE, :, :].data)
        speed = np.sqrt(u.astype(np.float64) ** 2 + v.astype(np.float64) ** 2)
        speed = np.where((u >= FILL_TOL) | (v >= FILL_TOL), FILL_VALUE, speed)

        for depth_pos, depth_label in enumerate(DEPTH_LABELS):
            for hour_pos in range(speed.shape[0]):
                field = speed[hour_pos, depth_pos]
                for site_nr, j, i in zip(sites["site_nr"], sites["gj"], sites["gi"]):
                    val, radius = nearest_wet_value(field, int(j), int(i), MAX_WET_SEARCH_RADIUS)
                    if radius > wet_radius_max[site_nr]:
                        wet_radius_max[site_nr] = radius
                    if not np.isnan(val):
                        records[(site_nr, depth_label)].append(val)

        # temperature: same file, one more variable read, no extra file-open cost
        traw = np.asarray(ds["temperature"][HOUR_SLICE, TEMP_DEPTH_SLICE, :, :].data)
        tvals = traw.astype(np.float64) * TEMP_SCALE + TEMP_OFFSET
        tvals = np.where(traw == TEMP_FILL_RAW, FILL_VALUE, tvals)
        for depth_pos, depth_label in enumerate(TEMP_DEPTH_LABELS):
            for hour_pos in range(tvals.shape[0]):
                field = tvals[hour_pos, depth_pos]
                for site_nr, j, i in zip(sites["site_nr"], sites["gj"], sites["gi"]):
                    val, radius = nearest_wet_value(field, int(j), int(i), MAX_WET_SEARCH_RADIUS)
                    if radius > wet_radius_max[site_nr]:
                        wet_radius_max[site_nr] = radius
                    if not np.isnan(val):
                        temp_records[(site_nr, depth_label, d.month)].append(val)

        elapsed = time.time() - t_start
        print(f"  [{n_done}/{n_total}] {d} ({N_HOURS} hours x {len(DEPTH_LABELS)} current depths "
              f"+ {len(TEMP_DEPTH_LABELS)} temp depths) ({elapsed:.0f}s elapsed)")

    rows = []
    for site_nr in sites["site_nr"]:
        row = {"site_nr": site_nr}
        n_samples = None
        for depth_label in DEPTH_LABELS:
            vals = np.array(records[(site_nr, depth_label)])
            prefix = f"current_{depth_label}"
            if vals.size:
                row[f"{prefix}_mean_ms"] = vals.mean()
                row[f"{prefix}_median_ms"] = np.median(vals)
                row[f"{prefix}_p10_ms"] = np.percentile(vals, 10)
                row[f"{prefix}_p90_ms"] = np.percentile(vals, 90)
            else:
                row[f"{prefix}_mean_ms"] = np.nan
                row[f"{prefix}_median_ms"] = np.nan
                row[f"{prefix}_p10_ms"] = np.nan
                row[f"{prefix}_p90_ms"] = np.nan
            n_samples = vals.size
        row["n_samples"] = n_samples
        rows.append(row)

    out = pd.DataFrame(rows).merge(
        sites[["site_nr", "grid_dist_km"]], on="site_nr", how="left"
    )
    out["wet_cell_search_radius"] = out["site_nr"].map(wet_radius_max)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"\nWrote {OUT.relative_to(ROOT)} ({len(out)} sites)")

    unresolved = out[out["n_samples"] == 0]
    if len(unresolved):
        print(f"  {len(unresolved)} sites have no wet cell within "
              f"{MAX_WET_SEARCH_RADIUS} grid steps -- left as NaN, not guessed")
    print("\ncurrent_3m_median_ms summary:")
    print(out["current_3m_median_ms"].describe().to_string())
    print("\ncurrent_15m_median_ms summary:")
    print(out["current_15m_median_ms"].describe().to_string())

    # --- temperature-by-depth, month-resolved ---
    temp_rows = []
    for site_nr in sites["site_nr"]:
        for month in range(1, 13):
            v3 = np.array(temp_records[(site_nr, "3m", month)])
            v25 = np.array(temp_records[(site_nr, "25m", month)])
            row = {"site_nr": site_nr, "month": month, "n_samples": min(v3.size, v25.size)}
            row["temp_3m_c"] = v3.mean() if v3.size else np.nan
            row["temp_25m_c"] = v25.mean() if v25.size else np.nan
            row["delta_25m_minus_3m_c"] = (
                row["temp_25m_c"] - row["temp_3m_c"]
                if v3.size and v25.size else np.nan
            )
            temp_rows.append(row)
    temp_out = pd.DataFrame(temp_rows)
    temp_out.to_csv(OUT_TEMP, index=False, encoding="utf-8-sig")
    print(f"\nWrote {OUT_TEMP.relative_to(ROOT)} ({len(temp_out)} site-month rows)")

    national = (
        temp_out.dropna(subset=["delta_25m_minus_3m_c"])
        .groupby("month")[["temp_3m_c", "temp_25m_c", "delta_25m_minus_3m_c"]]
        .mean()
        .reset_index()
    )
    national.to_csv(OUT_TEMP_NATIONAL, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT_TEMP_NATIONAL.relative_to(ROOT)} ({len(national)} months)")

    print("\nNational monthly delta (25m minus 3m, negative = colder at depth):")
    print(national.set_index("month")["delta_25m_minus_3m_c"].round(2).to_string())


if __name__ == "__main__":
    main()
