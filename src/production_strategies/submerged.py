"""Treatment schedules for protected cages, from the site's own records; no lice population model.

Submerged cage: keep a share s = R**beta of the lice treatment weeks, where R is the
pressure-weighted copepodid density in the fish depth band relative to the reference band
(PreventLice meanCopDensity; Myksvoll et al. 2018 lice model). Freshwater treatments are
always kept, as they also treat amoebic gill disease, which depth is not shown to prevent.
Where the method is an average (unknown non-medicinal method, synthetic break-even weeks), the
freshwater part f of the average is kept as well: kept share s + (1 - s) f.
"""
import math
from collections import Counter
import numpy as np
import pandas as pd
from aquaculture_model.treatments import treatment_events
from .conventional import prepare as prepare_temperature

INTERVENTION_FIELDS = ["intervention_methods", "intervention_notes",
                       "intervention_products", "intervention_action_types"]
# Average methods and the config field holding their freshwater share.
AVERAGE_METHODS = {"nonmedicinal_average": "nonmedicinal_average_freshwater_share",
                   "national_average": "national_average_freshwater_share"}


def lice_exposure_ratio(profile, dates, band, reference):
    """Pressure-weighted copepodid density in `band` relative to `reference`, from the data only.

    For each source week, average the seven daily profiles by depth and take the mean over the
    depths of each band that the lice model covers (PreventLice reaches about 19 m, so a 15-30 m
    band uses 15-19 m, its upper and most exposed part). Nothing is extrapolated. Weeks without
    data at both bands are skipped. R = sum(band means) / sum(reference means), so weeks with
    high infection pressure dominate.
    """
    data = profile.dropna(subset=["meanCopDensity"])
    sums = np.zeros(2)
    used = 0
    for start in pd.DatetimeIndex(dates):
        week = data.loc[data.date.between(start, start + pd.Timedelta(days=6))]
        mean = week.groupby("depth").meanCopDensity.mean()
        layers = [mean.loc[(mean.index >= lo) & (mean.index <= hi)] for lo, hi in (band, reference)]
        if any(layer.empty for layer in layers) or layers[1].sum() <= 0:
            continue
        sums += [layer.mean() for layer in layers]
        used += 1
    if used == 0:
        raise ValueError("No weeks with usable copepodid profiles for the lice-exposure rule")
    return float(sums[0] / sums[1]), used


def keep_lice_episode(number, share):
    """Spread retained episodes evenly: total kept = round(episodes x share)."""
    return math.floor(number * share + 0.5) > math.floor((number - 1) * share + 0.5)


def week_class(events, cfg):
    """(class, freshwater share) of a treatment week: 'freshwater' weeks are never removed."""
    methods = {e["method"] for e in events}
    if "freshwater" in methods:
        return "freshwater", 1.0
    for method, field in AVERAGE_METHODS.items():
        if method in methods:
            return method, getattr(cfg, field)
    return "known", 0.0


def remove_treatments(data, index):
    """Remove a whole treatment week, so fasting, growth loss and deaths all disappear."""
    data.loc[index, "intervention_count"] = 0
    for field in INTERVENTION_FIELDS:
        data.loc[index, field] = ""


def prepare(active, profile, strategy, cfg):
    """Temperatures at the cage depth and the kept treatment weeks; returns (data, audit, exposure)."""
    data = prepare_temperature(active, profile, strategy)
    # Average exposure over the observed active period: the weeks the treatment records come
    # from. Extension weeks past fallowing carry no treatments.
    observed = data.loc[~data["beyond_observed_fallow"].astype(bool), "date"]
    ratio, weeks_used = lice_exposure_ratio(
        profile, observed, (strategy.depth_min_m, strategy.depth_max_m),
        (strategy.lice_reference_depth_min_m, strategy.lice_reference_depth_max_m))
    share = ratio ** strategy.lice_exposure_power
    numbers, audit = Counter(), []
    for index, row in data.iterrows():
        events = treatment_events(row, cfg)
        if not events:
            continue
        kind, freshwater = week_class(events, cfg)
        kept_share = share + (1 - share) * freshwater
        numbers[kind] += 1  # each class is spread evenly on its own
        keep = keep_lice_episode(numbers[kind], kept_share)
        audit.append(dict(date=row.date, week_class=kind, kept_share=kept_share, retained=keep,
                          source_event_count=len(events), source_methods=row.get("intervention_methods", "")))
        if not keep:
            remove_treatments(data, index)
    exposure = dict(lice_exposure_ratio=ratio, retained_lice_share=share, lice_profile_weeks=weeks_used)
    return data, pd.DataFrame(audit), exposure
