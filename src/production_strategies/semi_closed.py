"""Semi-closed unit: no lice treatments of any kind, temperature at the intake depth."""
from aquaculture_model.treatments import clear_treatments
from .base import with_temperature


def prepare(active, profile, strategy, cfg):
    """Inputs with every treatment record removed: (data, lice exposure)."""
    data = with_temperature(active, profile, strategy)
    clear_treatments(data, data.index)
    return data, {}
