"""Full-cycle semi-closed production: no lice treatments of any kind, no other biological bonus."""
import pandas as pd
from aquaculture_model.treatments import treatment_events
from .conventional import prepare as prepare_temperature
from .submerged import remove_treatments


def prepare(active, profile, strategy, cfg):
    """Temperatures at the intake depth with every treatment week removed; returns (data, audit, exposure)."""
    if strategy.technology != "semi_closed":
        raise ValueError("Expected a semi_closed strategy")
    data = prepare_temperature(active, profile, strategy)
    audit = []
    for index, row in data.iterrows():
        events = treatment_events(row, cfg)
        if events:
            audit.append(dict(date=row.date, week_class="all", kept_share=0.0, retained=False,
                              source_event_count=len(events), source_methods=row.get("intervention_methods", "")))
            remove_treatments(data, index)
    return data, pd.DataFrame(audit), {}
