"""Weekly panel for fase 1 (ukeregresjon): one row per site and ISO week with fish.

Sample: the site-years of the stage 1 treatment sample (stage1_model.sample, chapter 5:
open-net conventional sites with reported fish), 2021-2025, read with the unchanged
stage 1 code. Weekly data from BarentsWatch (stage 1 raw downloads):

- fish present: "Trolig uten fisk" = Nei. Only weeks with fish are rows; a week
  without a report is never read as a week without treatment.
- treated (outcome): at least one treatment record that week (any method, including
  in-feed and records without a method; cleaner-fish stockings are not treatments).
- sea temperature at 3 m (the farm's own weekly reading) and the week's lice limit
  (0.2 in the spring period, otherwise 0.5).

Production cycles are runs of weeks with fish separated by at least MIN_FALLOW weeks
without fish. Only cycles whose stocking is observed (an observed fallow before them)
are used, so weeks since stocking and weeks since the last treatment are known.
"""
import datetime as dt
from pathlib import Path
import sys

import numpy as np
import pandas as pd

MIN_FALLOW = 4
YEARS = range(2021, 2026)
RAW = "stage1/data/raw"


def monday(year, week):
    return pd.Timestamp(dt.date.fromisocalendar(int(year), int(week), 1))


def stage1_site_years(root):
    """Site-year covariates and sample of chapter 5 (unchanged stage 1 code)."""
    sys.path.insert(0, str(Path(root) / "stage1"))
    from src.analysis import stage1_model as S
    t = S.assemble()
    s = t[S.sample(t, "treat")]
    cols = ["site_nr", "iso_year", "production_area_id", "cell", "sal", "curr_log2", "kernel_active", "temp", "lat"]
    return s[cols].rename(columns={"site_nr": "site", "temp": "temp_year"})


def load_weeks(root):
    d = pd.concat([pd.read_csv(Path(root) / RAW / f"barentswatch_lice_{y}.csv", low_memory=False) for y in YEARS])
    out = pd.DataFrame(dict(
        site=d["Lokalitetsnummer"].astype(int).to_numpy(),
        iso_year=d["År"].astype(int).to_numpy(), week=d["Uke"].astype(int).to_numpy(),
        fish=d["Trolig uten fisk"].eq("Nei").to_numpy(),
        temp=pd.to_numeric(d["Sjøtemperatur"], errors="coerce").to_numpy(),
        limit=pd.to_numeric(d["Lusegrense uke"], errors="coerce").to_numpy(),
        name=d["Lokalitetsnavn"].to_numpy()))
    out["date"] = [monday(y, w) for y, w in zip(out.iso_year, out.week)]
    out.loc[~out.temp.between(-2, 25), "temp"] = np.nan
    return out.drop_duplicates(["site", "date"]).sort_values(["site", "date"]).reset_index(drop=True)


def load_treated_weeks(root):
    d = pd.concat([pd.read_csv(Path(root) / RAW / f"barentswatch_treatments_{y}.csv") for y in YEARS])
    d = d.loc[d["Rensefisk"].isna() & d["ArtsId"].isna()]
    keys = pd.DataFrame(dict(site=d["Lokalitetsnummer"].astype(int), iso_year=d["År"].astype(int), week=d["Uke"].astype(int)))
    return keys.drop_duplicates().assign(treated=1)


def add_cycles(w):
    """Cycle id, weeks since stocking and weeks since the last treatment within the
    cycle, on a regular weekly grid per site (missing weeks count as without fish)."""
    parts = []
    for site, g in w.groupby("site", sort=False):
        g = g.set_index("date").asfreq("7D")
        g["site"] = site
        fish = g.fish.fillna(False).astype(bool).to_numpy()
        n = len(g)
        cycle = np.full(n, -1)
        cweek = np.full(n, np.nan)
        cid, i = 0, 0
        while i < n:
            if not fish[i]:
                i += 1
                continue
            start, j, gap = i, i, 0
            while j < n:
                gap = 0 if fish[j] else gap + 1
                if gap >= MIN_FALLOW:
                    break
                j += 1
            end = (j - gap) if j < n else n - 1 - _trailing(fish)
            known = start >= MIN_FALLOW and not fish[start - MIN_FALLOW:start].any()
            if known:
                cid += 1
                cycle[start:end + 1] = cid
                cweek[start:end + 1] = np.arange(1, end - start + 2)
            i = j + 1
        g["cycle"] = cycle
        g["cycle_week"] = cweek
        treated = g.treated.fillna(0).to_numpy()
        since = np.full(n, np.nan)
        last = None
        for k in range(n):
            if cycle[k] < 0:
                last = None
                continue
            if cweek[k] == 1:
                last = None
            since[k] = (k - last) if last is not None else np.nan
            if treated[k] > 0:
                last = k
        g["weeks_since_treatment"] = since
        parts.append(g.reset_index())
    return pd.concat(parts, ignore_index=True)


def _trailing(fish):
    k = 0
    for f in fish[::-1]:
        if f:
            break
        k += 1
    return k


def lagged_temperature(p, lags):
    """Mean sea temperature over the last k weeks (t-k .. t-1), per site; gaps of up to
    two weeks are interpolated within a site."""
    out = {}
    for k in lags:
        out[k] = []
    for site, g in p.groupby("site", sort=False):
        temp = g.temp.interpolate(limit=2, limit_area="inside")
        for k in lags:
            out[k].append(temp.shift(1).rolling(k, min_periods=max(1, k // 2)).mean())
    for k in lags:
        p[f"temp_lag{k}"] = pd.concat(out[k]).reindex(p.index)
    return p


def build_panel(root, lags=(1, 2, 4, 6, 8), with_flow=False):
    """Weekly rows with fish in known-start cycles of stage 1 sample site-years
    (and, with_flow, the sample flow: weeks, sites and cycles at each step)."""
    root = Path(root)
    weeks = load_weeks(root)
    weeks = weeks.merge(load_treated_weeks(root), on=["site", "iso_year", "week"], how="left")
    weeks["treated"] = weeks.treated.fillna(0).astype(int)
    weeks.loc[~weeks.fish, "treated"] = 0
    p = add_cycles(weeks)
    p = lagged_temperature(p, lags)
    sy = stage1_site_years(root)
    p = p.loc[p.fish.fillna(False).astype(bool)].copy()
    p["iso_year"] = p.iso_year.astype(int)
    flow = [dict(step="Steg 1-utvalget (lokalitetsår, kapittel 5)", weeks=None, sites=int(sy.site.nunique()), cycles=None,
                 site_years=int(len(sy)))]
    p = p.merge(sy, on=["site", "iso_year"], how="inner")
    flow.append(dict(step="Uker med fisk i disse lokalitetsårene (BarentsWatch)", weeks=int(len(p)), sites=int(p.site.nunique()),
                     cycles=None))
    p = p.loc[p.cycle.ge(1)].copy()
    p["cycle_key"] = p.site.astype(str) + "-" + p.cycle.astype(int).astype(str)
    flow.append(dict(step="I sykluser med observert utsett (brakklegging før)", weeks=int(len(p)), sites=int(p.site.nunique()),
                     cycles=int(p.cycle_key.nunique())))
    p["week_of_year"] = p.date.dt.isocalendar().week.astype(int).to_numpy()
    p["spring_limit"] = (p.limit < 0.35).astype(int)
    p = p.reset_index(drop=True)
    return (p, flow) if with_flow else p
