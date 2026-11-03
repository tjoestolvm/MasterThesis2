from __future__ import annotations

import re
from typing import Iterable
import numpy as np
import pandas as pd
from .config import ModelConfig, METHOD_RULES

# Method and note of a synthetic average treatment (break-even schedules): the effects and
# coverage of the average reported treatment in 2024-25.
NATIONAL_AVERAGE = "national_average"

def _split_pipe(value: object) -> list[str]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    return [x.strip() for x in str(value).split("|") if x.strip()]


def _method_rule(method_text: str, cfg: ModelConfig) -> dict:
    low = method_text.lower()
    for key, (name, fast_attr, delta_attr) in METHOD_RULES.items():
        if key in low:
            return {
                "method": name,
                "fasting_days": float(getattr(cfg, fast_attr)),
                "delta_tgc": float(getattr(cfg, delta_attr)),
            }
    # Missing or unrecognised method: keep the record, impose no biological effect.
    return {"method": "other", "fasting_days": 0.0, "delta_tgc": 0.0}


def _coverage_from_note(note: str, cfg: ModelConfig) -> float:
    low = note.lower()
    if low.strip() == NATIONAL_AVERAGE:
        return cfg.national_average_coverage
    if "hele lokaliteten" in low:
        return 1.0

    match = re.search(r"antall\s+merder\s*:\s*(\d+)", low)
    if match:
        n_cages = int(match.group(1))
        return float(np.clip(n_cages / cfg.site_cages, 0.0, 1.0))

    if "deler av lokaliteten" in low:
        return cfg.partial_site_coverage

    # Unknown scope: do not invent exposure.
    return 0.0


def treatment_events(row: pd.Series, cfg: ModelConfig) -> list[dict]:
    """Parse method/scope information into treatment events for one week."""
    methods = _split_pipe(row.get("intervention_methods"))
    notes = _split_pipe(row.get("intervention_notes"))
    count = int(row.get("intervention_count", 0) or 0)

    n = max(count, len(methods), len(notes))
    if n == 0:
        return []

    # Extend shorter fields rather than discarding reported interventions; a padded
    # record has no method and so no biological effect.
    methods = methods + [""] * (n - len(methods))
    notes = notes + [""] * (n - len(notes))

    events = []
    for method_text, note in zip(methods[:n], notes[:n]):
        rule = _method_rule(method_text, cfg)
        events.append(
            {
                **rule,
                "raw_method": method_text,
                "raw_note": note,
                "coverage": _coverage_from_note(note, cfg),
            }
        )
    # Products are a weekly list, not reliably position-aligned with methods.
    # Assign to a bath only when there is exactly one bath and no feed treatment
    # competing for the products; otherwise expose the ambiguity.
    products = _split_pipe(row.get("intervention_products"))
    bath_count = sum(e["method"] == "bath" for e in events)
    has_feed = any("fôr" in m.lower() or "forbehandling" in m.lower() for m in methods)
    for event in events:
        category = event["method"]
        reason = ""
        if category == "bath":
            category = "unresolved"
            reason = "ambiguous_or_missing_bath_product"
            if bath_count == 1 and not has_feed and products:
                kinds = {_bath_product_category(p) for p in products}
                if len(kinds) == 1 and None not in kinds:
                    category = kinds.pop()
                    reason = ""
        elif category == "other":
            category = "unresolved"
            reason = "unsupported_or_missing_method"
        event.update(mortality_category=category, mortality_unresolved_reason=reason,
                     raw_products=" | ".join(products))
        if event["method"] == "bath" and category in ("hydrogen_peroxide", "medicinal"):
            event["delta_tgc"] = float(getattr(cfg, f"delta_tgc_{category}"))  # growth loss of the bath product
    return events


def _bath_product_category(product: str) -> str | None:
    low = product.strip().lower()
    if low in {"hydrogenperoksid", "hydrogen peroxide", "hydrogenperoxide", "h2o2"}:
        return "hydrogen_peroxide"
    if low in {"azamethiphos", "azametiphos", "cypermethrin", "deltamethrin",
               "imidakloprid", "imidacloprid", "imidaclorid"}:
        return "medicinal"
    return None


def aggregate_treatment_effect(events: Iterable[dict], cfg: ModelConfig) -> dict:
    """
    Collapse possibly overlapping events to a site-level weekly effect.

    The 'max' policy is used because records do not always reveal whether two
    treatments in the same week concern the same cages. This avoids double-counting.
    """
    events = list(events)
    if not events:
        return {
            "coverage": 0.0,
            "fasting_days": 0.0,
            "post_delta_tgc": 0.0,
            "methods": "",
        }

    if cfg.overlap_policy != "max":
        raise NotImplementedError("Only overlap_policy='max' is implemented")

    coverage = max(e["coverage"] for e in events)
    fasting_days = max(e["fasting_days"] for e in events)
    # Most negative value = strongest post-treatment growth penalty.
    post_delta_tgc = min(e["delta_tgc"] for e in events)
    methods = " | ".join(e["method"] for e in events)
    return {
        "coverage": coverage,
        "fasting_days": fasting_days,
        "post_delta_tgc": post_delta_tgc,
        "methods": methods,
    }
