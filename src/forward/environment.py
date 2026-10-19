"""Weekly block bootstrap of the site's environment (PreventLice 2020-2025).

The site's own modelled profile (temperature and copepodid density by depth, daily) is
averaged to weeks. A simulated year is built from blocks of 6-8 consecutive historical
weeks:

- every depth and variable of a block comes from the same historical weeks, so the
  profile keeps its vertical structure and the link between temperature and lice
  larvae;
- a block starts at a historical week from the same time of year (within
  SEASON_WINDOW weeks), so the season is kept;
- among those, one of the CANDIDATES whose near-surface temperature anomaly is closest
  to the anomaly where the previous block ended is taken, so there are no jumps
  between blocks.

Temperature = the site's normal for that week of the year and depth + the block's
anomaly. Copepodid density is taken as it was in the block weeks.
"""
import numpy as np
import pandas as pd

SEASON_WINDOW = 3
CANDIDATES = 5
BLOCK_WEEKS = (6, 8)
SURFACE = (1, 5)


def iso_week(dates):
    return pd.DatetimeIndex(dates).isocalendar().week.to_numpy().astype(int)


class Environment:
    def __init__(self, profile):
        p = profile.dropna(subset=["meanTemp"]).copy()
        p["monday"] = p.date - pd.to_timedelta(p.date.dt.weekday, unit="D")
        days = p.groupby("monday").date.nunique()
        full = days.index[days.eq(7)]
        p = p.loc[p.monday.isin(full)]
        temp = p.pivot_table(index="monday", columns="depth", values="meanTemp", aggfunc="mean").sort_index()
        cop = p.pivot_table(index="monday", columns="depth", values="meanCopDensity", aggfunc="mean").reindex_like(temp)
        temp = temp.dropna(axis=1)
        self.depths = temp.columns.to_numpy()
        self.weeks = temp.index
        self.woy = iso_week(self.weeks)
        self.temp = temp.to_numpy()
        self.cop = cop.reindex(columns=temp.columns).fillna(0.0).to_numpy()
        normal = np.zeros((54, len(self.depths)))
        for w in range(1, 54):
            near = np.minimum(np.abs(self.woy - w), 53 - np.abs(self.woy - w)) <= 1
            normal[w] = self.temp[near].mean(axis=0) if near.any() else np.nan
        self.normal = normal
        self.anomaly = self.temp - normal[self.woy]
        surface = (self.depths >= SURFACE[0]) & (self.depths <= SURFACE[1])
        self.surface_anomaly = self.anomaly[:, surface].mean(axis=1)
        self.consecutive = np.r_[np.diff(self.weeks.values).astype("timedelta64[D]").astype(int) == 7, False]

    def _block_starts(self, woy):
        d = np.abs(self.woy - woy)
        return np.flatnonzero(np.minimum(d, 53 - d) <= SEASON_WINDOW)

    def draw(self, dates, rng):
        """Historical week index for every week in `dates` (weekly, ascending)."""
        target = iso_week(dates)
        idx = np.empty(len(dates), int)
        k, prev, used = 0, None, set()
        while k < len(dates):
            starts = self._block_starts(target[k])
            if prev is not None:
                fresh = np.array([s for s in starts if s not in used])  # not the block just used
                starts = fresh if len(fresh) else starts
                dist = np.abs(self.surface_anomaly[starts] - self.surface_anomaly[prev])
                starts = starts[np.argsort(dist)[:CANDIDATES]]
            j = int(rng.choice(starts))
            length = int(rng.integers(BLOCK_WEEKS[0], BLOCK_WEEKS[1] + 1))
            for _ in range(length):
                if k >= len(dates):
                    break
                idx[k] = j
                k += 1
                if j + 1 < len(self.weeks) and self.consecutive[j]:
                    j += 1
                else:
                    break
            prev = idx[k - 1]
            used = set(idx[max(0, k - BLOCK_WEEKS[1]):k])
        return idx

    def series(self, dates, idx, warming=0.0):
        """(temperature weeks x depths, copepodid weeks x depths) for the future weeks."""
        temp = self.normal[iso_week(dates)] + self.anomaly[idx] + warming
        return temp, self.cop[idx]

    def surface_temperature(self, temp):
        surface = (self.depths >= SURFACE[0]) & (self.depths <= SURFACE[1])
        return temp[:, surface].mean(axis=1)

    def profile(self, dates, temp, cop):
        """Daily PreventLice-format profile (each day of a week carries its week's value)."""
        weeks = len(dates)
        day = np.repeat(np.arange(weeks), 7)
        daily = np.repeat(pd.DatetimeIndex(dates).values, 7) + np.tile(np.arange(7), weeks) * np.timedelta64(1, "D")
        nz = len(self.depths)
        return pd.DataFrame(dict(date=np.repeat(daily, nz), depth=np.tile(self.depths, len(day)),
                                 meanTemp=temp[day].ravel(), meanCopDensity=cop[day].ravel()))
