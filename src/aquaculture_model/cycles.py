"""Production-cycle identification from weekly fallow/active site records."""
from __future__ import annotations

import pandas as pd

CYCLE_COLUMNS = [
    "cycle_id", "cycle_start", "cycle_last_active_week", "observed_fallow_start",
    "observed_fallow_end", "active_weeks_observed", "preceded_by_fallow",
    "followed_by_fallow", "complete_cycle",
]


def detect_cycles(df: pd.DataFrame) -> pd.DataFrame:
    """Find weekly active runs bracketed by adjacent reported fallow weeks.

    Unknown states and calendar gaps break runs. Both boundaries must be
    observed to call a cycle complete; IDs also include censored active runs.
    """
    x = df.sort_values("date").reset_index(drop=True)
    if x["date"].isna().any() or x["date"].duplicated().any():
        raise ValueError("Cycle detection requires unique, valid weekly dates.")
    states = [None if pd.isna(v) else bool(v) for v in x["is_fallow_clean"]]
    dates = x["date"].tolist()

    def adjacent(a, b):
        return dates[b] - dates[a] == pd.Timedelta(days=7)

    records = []
    i = 0
    while i < len(x):
        if states[i] is not False:
            i += 1
            continue
        start = i
        while i + 1 < len(x) and states[i + 1] is False and adjacent(i, i + 1):
            i += 1
        end = i
        before = start > 0 and states[start - 1] is True and adjacent(start - 1, start)
        after = end + 1 < len(x) and states[end + 1] is True and adjacent(end, end + 1)
        fallow_start = fallow_end = pd.NaT
        if after:
            j = end + 1
            fallow_start = dates[j]
            while j + 1 < len(x) and states[j + 1] is True and adjacent(j, j + 1):
                j += 1
            fallow_end = dates[j] + pd.Timedelta(days=7)
        records.append(dict(
            cycle_id=len(records) + 1, cycle_start=dates[start],
            cycle_last_active_week=dates[end], observed_fallow_start=fallow_start,
            observed_fallow_end=fallow_end, active_weeks_observed=end - start + 1,
            preceded_by_fallow=before, followed_by_fallow=after,
            complete_cycle=before and after,
        ))
        i += 1
    return pd.DataFrame(records, columns=CYCLE_COLUMNS)
