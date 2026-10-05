"""Deterministic counterfactual schedules; no prediction of lice or treatment need."""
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
    if any(e["method"] not in {"thermal", "mechanical", "bath"} for e in events):
        return False, "unresolved_method_or_indication"
    if not strategy.assume_reported_delousing_indication:
        return False, "indication_not_confirmed"
    return True, "lice_indication_assumed_from_export"


def prepare(active, profile, strategy, cfg, *, remove_all_eligible=False):
    data = prepare_temperature(active, profile, strategy)
    audit = []
    eligible_index = 0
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
            elif strategy.retained_episode_parity is not None:
                keep = eligible_index % 2 == strategy.retained_episode_parity
            eligible_index += 1
        audit.append(dict(date=row.date, eligible_episode_number=number,
            eligible=eligible, eligibility_reason=reason, retained=keep,
            source_event_count=len(events), source_methods=row.get("intervention_methods", ""),
            source_notes=row.get("intervention_notes", ""),
            source_products=row.get("intervention_products", "")))
        if not keep:
            # Remove the complete episode, so fasting, TGC carry-over and deaths
            # are all recalculated by the same biological engine.
            data.loc[index, "intervention_count"] = 0
            for field in INTERVENTION_FIELDS:
                data.loc[index, field] = ""
    return data, pd.DataFrame(audit)
