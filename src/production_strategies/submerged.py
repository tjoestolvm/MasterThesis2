"""Submerged cage: the site's own treatment weeks, thinned by the lice exposure at depth.

Keep a share s = R**beta of the treatment weeks, where R is the pressure-weighted copepodid
density in the fish depth band relative to the reference band (PreventLice meanCopDensity;
Myksvoll et al. 2018 lice model). Freshwater treatments are always kept, as they also treat
amoebic gill disease, which depth is not shown to prevent: in a removed week, its freshwater
records stay. Where the method is an average (unknown non-medicinal method, synthetic break-even
weeks), its freshwater part f is kept too: of the removed average weeks a share f stays as a
freshwater treatment, so s + (1 - s) f of them keep a treatment. No lice population model.
"""
import math
from collections import Counter
import numpy as np
import pandas as pd
from aquaculture_model.treatments import treatment_events, keep_records
from .conventional import with_temperature

# Average methods and the config field holding their freshwater share.
AVERAGE_METHODS = {"nonmedicinal_average": "nonmedicinal_average_freshwater_share",
                   "national_average": "national_average_freshwater_share"}
FRESHWATER = "ferskvannsbehandling"


def lice_exposure_ratio(profile, dates, band, reference):
    """Pressure-weighted copepodid density in `band` relative to `reference`, from the data only.

    For each week, average the seven daily profiles by depth and take the mean over the depths
    of each band that the lice model covers (PreventLice reaches about 19 m, so a 15-30 m band
    uses 15-19 m, its upper and most exposed part). Nothing is extrapolated. Weeks without data
    in both bands are skipped. R = sum(band means) / sum(reference means), so weeks with high
    infection pressure dominate. Returns (R, weeks used).
    """
    starts = pd.DatetimeIndex(dates).sort_values()
    data = profile.dropna(subset=["meanCopDensity"])
    week = starts[np.clip(starts.searchsorted(data.date, side="right") - 1, 0, None)]
    inside = (data.date.to_numpy() >= week) & (data.date.to_numpy() - week < pd.Timedelta(days=7))
    by_depth = data[inside].groupby([week[inside], "depth"]).meanCopDensity.mean().unstack()
    def band_mean(lo, hi):
        return by_depth.loc[:, (by_depth.columns >= lo) & (by_depth.columns <= hi)].mean(axis=1)
    fish, ref = band_mean(*band), band_mean(*reference)
    used = fish.notna() & ref.gt(0)
    if not used.any():
        raise ValueError("No weeks with usable copepodid profiles for the lice-exposure rule")
    return float(fish[used].sum() / ref[used].sum()), int(used.sum())


def keep_lice_episode(number, share):
    """Spread kept weeks evenly: of the first n weeks, round(n x share) are kept."""
    return math.floor(number * share + 0.5) > math.floor((number - 1) * share + 0.5)


def prepare(active, profile, strategy, cfg):
    """Temperatures at the cage depth and the kept treatment weeks: (data, audit, lice exposure)."""
    data = with_temperature(active, profile, strategy)
    # Exposure over the observed active period: the weeks the treatment records come from.
    observed = data.loc[~data["beyond_observed_fallow"].astype(bool), "date"]
    ratio, weeks_used = lice_exposure_ratio(
        profile, observed, (strategy.depth_min_m, strategy.depth_max_m),
        (strategy.lice_reference_depth_min_m, strategy.lice_reference_depth_max_m))
    share = ratio ** strategy.lice_exposure_power
    numbers, audit = Counter(), []
    for index, row in data.iterrows():
        events = treatment_events(row, cfg)
        methods = [e["method"] for e in events]
        if not events or all(m == "freshwater" for m in methods):
            continue
        # Weeks are spread evenly within each class: weeks with an average method, other weeks.
        kind = next((m for m in methods if m in AVERAGE_METHODS), "known")
        numbers[kind] += 1
        outcome = "kept" if keep_lice_episode(numbers[kind], share) else "removed"
        if outcome == "removed" and kind in AVERAGE_METHODS:
            numbers[kind + " as freshwater"] += 1
            if keep_lice_episode(numbers[kind + " as freshwater"], getattr(cfg, AVERAGE_METHODS[kind])):
                outcome = "kept as freshwater"
        if outcome != "kept":
            # Drop the week's records except freshwater (and the average itself, if kept as freshwater).
            stays = {"freshwater", kind} if outcome == "kept as freshwater" else {"freshwater"}
            keep_records(data, index, [FRESHWATER if m in stays else None for m in methods])
        audit.append(dict(date=row.date, week_class=kind, outcome=outcome, retained=outcome == "kept",
                          source_methods=row.get("intervention_methods", "")))
    exposure = dict(lice_exposure_ratio=ratio, retained_lice_share=share, lice_profile_weeks=weeks_used)
    return data, pd.DataFrame(audit), exposure
