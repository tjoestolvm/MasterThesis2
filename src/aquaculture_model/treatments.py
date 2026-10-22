from __future__ import annotations

import re
from typing import Iterable
import numpy as np
import pandas as pd
from .config import ModelConfig, METHOD_RULES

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
    # Unknown or missing method (user decision 2026-10-20): counted as a mechanical
    # treatment (fasting, growth loss and mortality as mechanical) and flagged as
    # assumed, so the report can show that the method was not resolved.
    name, fast_attr, delta_attr = METHOD_RULES["mekanisk"]
    return {"method": name, "fasting_days": float(getattr(cfg, fast_attr)),
            "delta_tgc": float(getattr(cfg, delta_attr)), "assumed_mechanical": True}


def _coverage_from_note(note: str, cfg: ModelConfig) -> float:
    low = note.lower()
    if "hele lokaliteten" in low:
        return 1.0

    match = re.search(r"antall\s+merder\s*:\s*(\d+)", low)
    if match:
        n_cages = int(match.group(1))
        return float(np.clip(n_cages / cfg.cages, 0.0, 1.0))

    if "deler av lokaliteten" in low:
        return cfg.partial_site_coverage

    # Unknown scope (user decision 2026-10-20): counted as part of the site, flagged.
    return cfg.partial_site_coverage


def _scope_unknown(note: str) -> bool:
    low = note.lower()
    return not ("hele lokaliteten" in low or "deler av lokaliteten" in low
                or re.search(r"antall\s+merder\s*:\s*(\d+)", low))


def treatment_events(row: pd.Series, cfg: ModelConfig) -> list[dict]:
    """Parse method/scope information into treatment events for one week."""
    methods = _split_pipe(row.get("intervention_methods"))
    notes = _split_pipe(row.get("intervention_notes"))
    count = int(row.get("intervention_count", 0) or 0)

    n = max(count, len(methods), len(notes))
    if n == 0:
        return []

    # Extend shorter fields rather than discarding reported interventions.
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
                "assumed_coverage": _scope_unknown(note),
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
        if event["method"] == "bath" and category in ("hydrogen_peroxide", "medicinal"):
            # Growth loss of the bath product (Walde et al. 2023, Table 2).
            event["delta_tgc"] = float(getattr(cfg, f"delta_tgc_{category}"))
        if event.get("assumed_mechanical"):
            reason = "unsupported_or_missing_method"
        if category == "unresolved":
            # Bath without a resolvable product (user decision 2026-10-20): mortality
            # as a mechanical treatment, flagged as assumed.
            category = "mechanical"
            event["assumed_mechanical"] = True
        event.setdefault("assumed_mechanical", False)
        event.update(mortality_category=category, mortality_unresolved_reason=reason,
                     raw_products=" | ".join(products))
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

    v0.1 uses the 'max' policy because records do not always reveal whether
    two treatments in the same week concern the same cages. This avoids
    double-counting. An upper-bound/disjoint policy can be added later.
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
        raise NotImplementedError("Only overlap_policy='max' is implemented in v0.1")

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
