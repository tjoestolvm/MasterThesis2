"""
Audit and manifest the local PreventLice corpus.

PreventLice is an IMR / FHF research product: daily, depth-resolved modelled
temperature, salinity, current, copepodid density and wave height per aquaculture
locality. Temperature / salinity / current derive from NorFjords-160, wave height
from MyWaveWAM800, copepodid density from the IMR lice-dispersal framework. The
published dataset is on Zenodo under CC BY 4.0 -- provenance and licence are
documented separately under `docs/evidence/`.

This module **reads only what is already on disk**. It never fetches. The corpus
was obtained by hand and a bulk refetch is explicitly out of scope.

Two things it exists to establish:

1. **`depth` is the vertical coordinate of the modelled profile, not bathymetry.**
   Maximum profile depth may or may not proxy local water depth; this module
   measures it and validates against NYTEK anchor depth where both exist, but
   draws no conclusion on its own. Nothing downstream may read max profile depth
   as site depth without the evidence note supporting it.

2. **Which variables vary with depth and which are stored once per day.** A
   variable that is constant across the profile but repeated on every depth row
   will be silently over-weighted by any naive groupby.

Writes:
    data/processed/preventlice_manifest.csv       one row per file
    data/processed/preventlice_variable_qa.csv    per-variable coverage
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data" / "raw" / "PreventLice"
FRAME = ROOT / "data" / "processed" / "population_frame.csv"
NYTEK = ROOT / "data" / "processed" / "nytek_sites.csv"
OUT_MANIFEST = ROOT / "data" / "processed" / "preventlice_manifest.csv"
OUT_VARQA = ROOT / "data" / "processed" / "preventlice_variable_qa.csv"

FNAME_RE = re.compile(r"site_(\d+)_raw\.csv$")
VARS = ["meanTemp", "meanSal", "meanCurrSpd", "95PercCurrSpd",
        "meanCopDensity", "SignWaveHeight", "do"]


def _sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def audit_file(path: Path) -> tuple[dict, list[dict]]:
    """Return (manifest row, per-variable rows) for one locality file."""
    m = FNAME_RE.search(path.name)
    site_nr = int(m.group(1)) if m else None
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    row = {
        "filename": path.name,
        "site_nr": site_nr,
        "bytes": path.stat().st_size,
        "sha256": _sha256(path),
        "n_rows": len(df),
        "date_min": df["date"].min(),
        "date_max": df["date"].max(),
        "n_dates": int(df["date"].nunique()),
        "depth_min": int(df["depth"].min()),
        "depth_max": int(df["depth"].max()),
        "n_depths": int(df["depth"].nunique()),
        "schema": ",".join(df.columns),
    }

    # Depth-varying vs once-per-day. A variable stored once per day is repeated
    # verbatim on every depth row; measure that rather than assuming it.
    per_var = []
    for v in VARS:
        if v not in df.columns:
            per_var.append({"site_nr": site_nr, "variable": v, "present": False})
            continue
        s = df[v]
        nn = s.notna()
        sub = df.loc[nn, ["date", "depth", v]]
        if len(sub):
            # how many distinct values within a date, averaged over dates
            per_date_nunique = sub.groupby("date")[v].nunique()
            varies_with_depth = bool((per_date_nunique > 1).mean() > 0.5)
            dmin, dmax = int(sub["depth"].min()), int(sub["depth"].max())
            dates_covered = int(sub["date"].nunique())
            d0, d1 = sub["date"].min(), sub["date"].max()
        else:
            varies_with_depth, dmin, dmax, dates_covered = False, -1, -1, 0
            d0 = d1 = pd.NaT
        per_var.append({
            "site_nr": site_nr, "variable": v, "present": True,
            "n_nonnull": int(nn.sum()),
            "pct_cells_nonnull": round(100 * nn.mean(), 2),
            "varies_with_depth": varies_with_depth,
            "depth_min": dmin, "depth_max": dmax,
            "n_dates_covered": dates_covered,
            "date_min": d0, "date_max": d1,
        })
    return row, per_var


def main() -> None:
    if not CORPUS.exists():
        raise FileNotFoundError(f"{CORPUS} not found")
    files = sorted(CORPUS.glob("site_*_raw.csv"))
    print(f"Auditing {len(files)} PreventLice files in {CORPUS.relative_to(ROOT)} "
          "(reading only; no fetch)\n")

    rows, var_rows = [], []
    for i, p in enumerate(files, 1):
        r, vs = audit_file(p)
        rows.append(r)
        var_rows.extend(vs)
        if i % 100 == 0:
            print(f"  {i}/{len(files)}")

    man = pd.DataFrame(rows).sort_values("site_nr")
    var = pd.DataFrame(var_rows)
    man.to_csv(OUT_MANIFEST, index=False, encoding="utf-8-sig")
    var.to_csv(OUT_VARQA, index=False, encoding="utf-8-sig")

    # ---- match against the RQ1 population --------------------------------
    frame = pd.read_csv(FRAME, encoding="utf-8-sig")
    pop = set(frame.loc[frame["in_rq1_population"], "site_nr"].astype(int))
    have = set(man["site_nr"].dropna().astype(int))

    print(f"\n=== corpus vs RQ1 population ===")
    print(f"  files                         : {len(man)}")
    print(f"  distinct locality ids         : {man['site_nr'].nunique()}")
    print(f"  RQ1 population                : {len(pop)}")
    print(f"  in population AND have file   : {len(pop & have)} "
          f"({100 * len(pop & have) / len(pop):.1f}% of population)")
    print(f"  in population, NO file        : {len(pop - have)}")
    print(f"  have file, NOT in population  : {len(have - pop)}")

    print(f"\n=== vintage ===")
    print(f"  earliest date across corpus   : {man['date_min'].min()}")
    print(f"  latest date across corpus     : {man['date_max'].max()}")
    print(f"  files ending 2025 or later    : "
          f"{int((man['date_max'] >= '2025-01-01').sum())} of {len(man)}")
    print(f"  distinct schemas              : {man['schema'].nunique()}")

    print(f"\n=== depth profile (NOT bathymetry) ===")
    print(man["depth_max"].describe().round(1).to_string())
    for cap in (19, 20, 21, 50, 100):
        n = int((man["depth_max"] == cap).sum())
        if n:
            print(f"  files with depth_max exactly {cap:>3} m: {n}")

    print(f"\n=== variables: depth-varying vs once-per-day ===")
    g = var[var["present"]].groupby("variable").agg(
        n_files=("site_nr", "size"),
        pct_files_varying_with_depth=("varies_with_depth",
                                      lambda s: round(100 * s.mean(), 1)),
        median_pct_cells_nonnull=("pct_cells_nonnull", "median"),
        min_depth=("depth_min", "min"), max_depth=("depth_max", "max"),
        median_dates=("n_dates_covered", "median"))
    print(g.to_string())

    # ---- validate max profile depth against NYTEK anchor depth -----------
    if NYTEK.exists():
        ny = pd.read_csv(NYTEK, encoding="utf-8-sig")
        col = next((c for c in ny.columns if "anchor" in c.lower()), None)
        if col:
            j = man.merge(ny[["site_nr", col]].dropna(), on="site_nr", how="inner")
            if len(j) > 10:
                print(f"\n=== max profile depth vs NYTEK {col} (n={len(j)}) ===")
                print(f"  mean profile depth {j['depth_max'].mean():.1f} m  vs  "
                      f"mean anchor depth {j[col].mean():.1f} m")
                print(f"  Pearson  {j['depth_max'].corr(j[col]):.3f}")
                print(f"  Spearman {j['depth_max'].corr(j[col], method='spearman'):.3f}")
                print("  NOTE: anchors extend outside the cage footprint into deeper "
                      "water, so the two measure different things. Neither is "
                      "site bathymetry without documentary support.")

    print(f"\nWrote {OUT_MANIFEST.relative_to(ROOT)}")
    print(f"Wrote {OUT_VARQA.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
