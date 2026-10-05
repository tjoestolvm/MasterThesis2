"""Prepare a conventional reference from unchanged records or matched-source temperatures."""
from .base import weekly_depth_temperature


def prepare(active, profile, strategy):
    data = active.copy()
    if strategy.temperature_source == "preventlice":
        data["temperature_celsius"] = weekly_depth_temperature(
            profile, data.date, strategy.depth_min_m, strategy.depth_max_m).to_numpy()
        # Existing flag denotes absence of input filling, not a claim of measurement.
        data["temperature_observed"] = True
    return data
