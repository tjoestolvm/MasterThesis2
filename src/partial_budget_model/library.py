"""Library of real open-net production cycles from the lusekoordinering.no export.

A cycle is a run of consecutive weeks with fish in the sea (is_fallow == False) at one
site. Cycles cut by the start or end of the export, and cycles shorter or longer than the
configured bounds, are left out. For each cycle the weekly treatment reports are kept
exactly as exported (the same fields the biology reads), so a cycle can be laid over any
case site as a borrowed lice situation.
"""
from pathlib import Path

import pandas as pd

FIELDS = ["intervention_count", "intervention_action_types", "intervention_methods",
          "intervention_products", "intervention_notes"]
COLUMNS = ["locality_id", "locality_name", "production_area_code", "week_label", "is_fallow", *FIELDS]


def eligible_sites(population_csv, nonconventional_csv):
    """Sea sites with a commercial food-fish permit for salmon, no special purpose, and not
    a closed, semi-closed or submerged installation (stage 1 lists)."""
    pop = pd.read_csv(population_csv)
    keep = pop.loc[pop.is_sea.astype(bool) & pop.is_commercial.astype(bool) & pop.permitted_for_salmon.astype(bool)
                   & pop.is_matfisk.astype(bool) & ~pop.is_special_purpose.astype(bool), "site_nr"]
    non = pd.read_csv(nonconventional_csv)
    excluded = set(non.loc[non.excluded.astype(bool), "site_nr"])
    return set(int(s) for s in keep) - excluded


def load(path, sites=None):
    df = pd.read_csv(path, sep=";", usecols=COLUMNS, low_memory=False)
    if sites is not None:
        df = df.loc[df.locality_id.isin(sites)]
    df["date"] = pd.to_datetime(df.week_label, errors="coerce")
    df = df.dropna(subset=["date"]).sort_values(["locality_id", "date"])
    df = df.drop_duplicates(["locality_id", "date"], keep="first")
    return df.reset_index(drop=True)


def cycles(df, min_weeks, max_weeks, first_stocking_year):
    """(table of cycles, {cycle_id: weekly treatment frame}) for complete cycles."""
    first, last = df.date.min(), df.date.max()
    rows, weeks = [], {}
    for site, g in df.groupby("locality_id", sort=True):
        g = g.reset_index(drop=True)
        fish = g.is_fallow.eq(False)
        # A new run starts where fish status changes or a week is missing.
        gap = g.date.diff().ne(pd.Timedelta(days=7))
        run = (fish.ne(fish.shift()) | gap).cumsum()
        for _, s in g.loc[fish].groupby(run[fish]):
            start, end, n = s.date.iloc[0], s.date.iloc[-1], len(s)
            if start <= first or end >= last or not min_weeks <= n <= max_weeks:
                continue
            if start.year < first_stocking_year:
                continue
            cid = f"{site}_{start:%Y%m%d}"
            frame = s[FIELDS].reset_index(drop=True).copy()
            frame["intervention_count"] = pd.to_numeric(frame.intervention_count, errors="coerce").fillna(0)
            for f in FIELDS[1:]:
                frame[f] = frame[f].fillna("").astype(str)
            weeks[cid] = frame
            rows.append(dict(cycle_id=cid, site=int(site), site_name=str(s.locality_name.iloc[0]),
                             production_area=int(s.production_area_code.iloc[0]) if pd.notna(s.production_area_code.iloc[0]) else None,
                             stocked=start, last_week=end, weeks=n,
                             treatment_weeks=int(frame.intervention_count.gt(0).sum())))
    return pd.DataFrame(rows), weeks


def build(root, settings):
    root = Path(root)
    sf = settings["site_filter"]
    sites = eligible_sites(root / sf["population"], root / sf["nonconventional"])
    df = load(root / settings["source"], sites)
    lo, hi = settings["cycle_weeks"]
    return cycles(df, lo, hi, settings["first_stocking_year"])


def matching(table, production_area, stocked, window_weeks):
    """Cycles in the production area whose stocking week is within ±window of the case's,
    ignoring the year (so the season matches)."""
    t = table.loc[table.production_area.eq(production_area)].copy()
    case_doy = pd.Timestamp(stocked).dayofyear
    d = (t.stocked.dt.dayofyear - case_doy).abs()
    d = d.where(d <= 183, 366 - d)
    return t.loc[d <= window_weeks * 7].reset_index(drop=True)
