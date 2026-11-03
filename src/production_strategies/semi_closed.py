"""Semi-closed unit: no lice treatments of any kind, temperature at the intake depth."""
import pandas as pd
from aquaculture_model.treatments import treatment_events, clear_treatments
from .conventional import with_temperature


def prepare(active, profile, strategy, cfg):
    """Inputs with every treatment week removed: (data, treatment-week audit, lice exposure)."""
    data = with_temperature(active, profile, strategy)
    treated = [index for index, row in data.iterrows() if treatment_events(row, cfg)]
    audit = pd.DataFrame(dict(date=data.date[treated], week_class="all", outcome="removed", retained=False,
                              source_methods=data.intervention_methods[treated])).reset_index(drop=True)
    clear_treatments(data, treated)
    return data, audit, {}
