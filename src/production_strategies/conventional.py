"""Conventional open net: the site's reported treatments, PreventLice temperature at 1-15 m."""
import pandas as pd
from .base import weekly_depth_temperature


def with_temperature(active, profile, strategy):
    """The weekly records with the temperature of the strategy's depth band."""
    data = active.copy()
    data["temperature_celsius"] = weekly_depth_temperature(
        profile, data.date, strategy.depth_min_m, strategy.depth_max_m).to_numpy()
    return data


def prepare(active, profile, strategy, cfg):
    """Inputs for the run: (data, treatment-week audit, lice exposure); all treatments are kept."""
    return with_temperature(active, profile, strategy), pd.DataFrame(), {}
