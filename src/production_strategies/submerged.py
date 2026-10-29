"""Deterministic counterfactual treatment schedules; no lice population model.

Submerged retention is either the legacy alternate-episode rule or the site-specific
lice-exposure rule: keep a share R**beta of eligible lice episodes, where R is the
pressure-weighted copepodid density in the fish depth band relative to the
reference band (PreventLice meanCopDensity; Myksvoll et al. 2018 lice model).
"""
import math
import numpy as np
import pandas as pd
from aquaculture_model.treatments import treatment_events
from .conventional import prepare as prepare_temperature

INTERVENTION_FIELDS = ["intervention_methods", "intervention_notes",
                       "intervention_products", "intervention_action_types"]


def episode_eligibility(row, cfg, strategy):
    events = treatment_events(row, cfg)
    if not events:
        return False, "no_event"
    text = " ".join(str(row.get(k, "")) for k in INTERVENTION_FIELDS).lower()
    if any(word in text for word in ("agd", "amoeb", "gjelle", "disease")):
        return False, "possible_non_lice_indication"
    # Every method counts: the records are reported measures against salmon lice (thermal,
    # mechanical, freshwater, bath, in-feed and other). Freshwater may also target gill disease;
    # the reports do not say so, unless a note does (above).
    if not strategy.assume_reported_delousing_indication:
        return False, "indication_not_confirmed"
    return True, "lice_indication_assumed_from_export"


# Depth range used to fit the weekly log-linear decline of copepodid density.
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
        means = [layer.mean() for layer in layers]
        sums += means
        used += 1
    if used == 0:
        raise ValueError("No weeks with usable copepodid profiles for the lice-exposure rule")
    return float(sums[0] / sums[1]), used


def keep_lice_episode(number, share):
    """Spread retained episodes evenly: total kept = round(eligible x share)."""
    return math.floor(number * share + 0.5) > math.floor((number - 1) * share + 0.5)


def prepare(active, profile, strategy, cfg, *, remove_all_eligible=False):
    data = prepare_temperature(active, profile, strategy)
    audit = []
    eligible_index = 0
    ratio = share = weeks_used = None
    if strategy.lice_exposure_power is not None and not remove_all_eligible:
        # Average exposure over the observed active period: the weeks the treatment
        # records come from. Extension weeks past fallowing carry no treatments.
        observed = (data.loc[~data["beyond_observed_fallow"].astype(bool), "date"]
                    if "beyond_observed_fallow" in data else data.date)
        ratio, weeks_used = lice_exposure_ratio(
            profile, observed, (strategy.depth_min_m, strategy.depth_max_m),
            (strategy.lice_reference_depth_min_m, strategy.lice_reference_depth_max_m))
        share = ratio ** strategy.lice_exposure_power
    for index, row in data.iterrows():
        events = treatment_events(row, cfg)
        if not events:
            continue
        eligible, reason = episode_eligibility(row, cfg, strategy)
        keep = True
        number = None
        if eligible:
            number = eligible_index + 1
            if remove_all_eligible:
                keep = False
            elif share is not None:
                keep = keep_lice_episode(number, share)
            elif strategy.retained_episode_parity is not None:
                keep = eligible_index % 2 == strategy.retained_episode_parity
            eligible_index += 1
        audit.append(dict(date=row.date, eligible_episode_number=number,
            eligible=eligible, eligibility_reason=reason, retained=keep,
            source_event_count=len(events), source_methods=row.get("intervention_methods", ""),
            source_notes=row.get("intervention_notes", ""),
            source_products=row.get("intervention_products", ""),
            **({} if share is None else dict(lice_exposure_ratio=ratio, retained_lice_share=share,
                                              lice_profile_weeks=weeks_used))))
        if not keep:
            # Remove the complete episode, so fasting, TGC carry-over and deaths
            # are all recalculated by the same biological engine.
            data.loc[index, "intervention_count"] = 0
            for field in INTERVENTION_FIELDS:
                data.loc[index, field] = ""
    return data, pd.DataFrame(audit)
