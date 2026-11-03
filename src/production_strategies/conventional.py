"""Conventional open net: the site's reported treatments, PreventLice temperature at 1-15 m."""
from .base import with_temperature


def prepare(active, profile, strategy, cfg):
    """Inputs for the run: (data, lice exposure); all treatments are kept."""
    return with_temperature(active, profile, strategy), {}
