"""Treatment records: method, coverage and effects of each week's treatments.

Effects per method are in ModelConfig (Walde et al. 2023, Table 2, and the 2024-25 averages).
Several records in one week may concern the same cages, so a week's effect is the largest
coverage, the longest fasting and the strongest growth loss of its records with a biological effect
(no double counting); records without fasting or growth loss (in-feed, unresolved methods) add no coverage.
"""
import re
import pandas as pd
from .mortality import baseline_weekly_mortality, treatment_mortality_probability

INTERVENTION_FIELDS = ["intervention_methods", "intervention_notes",
                       "intervention_products", "intervention_action_types"]
# Method and note of a synthetic average treatment (break-even schedules): the effects and
# coverage of the average reported treatment in 2024-25.
NATIONAL_AVERAGE = "national_average"
# Text in the reported method -> method; effects are the ModelConfig fields named after the method.
METHODS = {
    "ikke-medikamentell": "nonmedicinal_average",  # before 2024: non-medicinal, method not reported
    "annen behandling": "nonmedicinal_average",
    "termisk": "thermal",
    "mekanisk": "mechanical",
    "ferskvann": "freshwater",
    "badebehandling": "bath",
    "fôrbehandling": "feed",
    NATIONAL_AVERAGE: NATIONAL_AVERAGE,
}
HYDROGEN_PEROXIDE = {"hydrogenperoksid", "hydrogen peroxide", "hydrogenperoxide", "h2o2"}
MEDICINAL_BATH = {"azamethiphos", "azametiphos", "cypermethrin", "deltamethrin",
                  "imidakloprid", "imidacloprid", "imidaclorid"}


def _split(value):
    return [] if pd.isna(value) else [x.strip() for x in str(value).split("|") if x.strip()]


def _method(text):
    low = text.lower()
    return next((method for key, method in METHODS.items() if key in low), "other")


def _coverage(note, cfg):
    """Share of the site treated: whole site, k cages of the site's positions, or part of the site."""
    low = note.lower()
    if low.strip() == NATIONAL_AVERAGE:
        return cfg.national_average_coverage
    if "hele lokaliteten" in low:
        return 1.0
    match = re.search(r"antall\s+merder\s*:\s*(\d+)", low)
    if match and cfg.site_cages:
        return min(1.0, int(match.group(1)) / cfg.site_cages)
    if "deler av lokaliteten" in low:
        return cfg.partial_site_coverage
    return 0.0  # unknown scope: no exposure is invented


def _bath_product(product):
    low = product.strip().lower()
    return "hydrogen_peroxide" if low in HYDROGEN_PEROXIDE else "medicinal" if low in MEDICINAL_BATH else None


def treatment_events(row, cfg):
    """The week's treatment records as events: method, mortality category, coverage and effects.

    A record without a recognised method has no effect (category 'unresolved'). A bath takes the
    category of its product when the week has one bath, no in-feed treatment and one kind of
    product; otherwise it is 'unresolved' with the medicinal growth loss and no mortality.
    """
    methods, notes = _split(row.get("intervention_methods")), _split(row.get("intervention_notes"))
    n = max(int(row.get("intervention_count", 0) or 0), len(methods), len(notes))
    methods += [""] * (n - len(methods))
    notes += [""] * (n - len(notes))
    events = [dict(method=_method(m), coverage=_coverage(note, cfg)) for m, note in zip(methods, notes)]
    kinds = {_bath_product(p) for p in _split(row.get("intervention_products"))}
    one_bath = sum(e["method"] == "bath" for e in events) == 1 and not any(e["method"] == "feed" for e in events)
    bath_category = kinds.pop() if one_bath and len(kinds) == 1 and None not in kinds else "unresolved"
    for e in events:
        method = e["method"]
        if method == "other":
            e.update(category="unresolved", fasting_days=0.0, delta_tgc=0.0)
            continue
        e.update(category=bath_category if method == "bath" else method,
                 fasting_days=getattr(cfg, f"fasting_days_{method}"), delta_tgc=getattr(cfg, f"delta_tgc_{method}"))
        if method == "bath" and bath_category != "unresolved":
            e["delta_tgc"] = getattr(cfg, f"delta_tgc_{bath_category}")
    return events


def clear_treatments(data, index):
    """Remove whole treatment weeks (rows `index`), so all their effects disappear."""
    data.loc[index, "intervention_count"] = 0
    for field in INTERVENTION_FIELDS:
        if field in data:
            data.loc[index, field] = ""


def keep_records(data, index, methods):
    """Keep some of the records of week `index`: methods[i] is the new method text of record i, None to drop it.

    The week's products are kept only if a bath remains.
    """
    row = data.loc[index]
    kept = [i for i, m in enumerate(methods) if m is not None]
    for field in ("intervention_notes", "intervention_action_types"):
        values = _split(row.get(field))
        data.loc[index, field] = " | ".join(values[i] for i in kept if i < len(values))
    data.loc[index, "intervention_methods"] = " | ".join(methods[i] for i in kept)
    if not any(_method(methods[i]) == "bath" for i in kept):
        data.loc[index, "intervention_products"] = ""
    data.loc[index, "intervention_count"] = len(kept)


def has_effect(event):
    """True if a record changes growth: it has fasting days or a growth loss (not in-feed or unresolved)."""
    return event["fasting_days"] > 0 or event["delta_tgc"] != 0


def weekly_treatments(data, cfg):
    """One row per week: temperature, treatment effect, the previous week's effect, mortality rates.

    Coverage, fasting and TGC change are the weekly maximum (minimum for the TGC change) over the
    records with a biological effect (has_effect); treatment mortality pairs each record's coverage
    with its own loss (mortality.treatment_mortality_probability).
    """
    rows, post_coverage, post_delta = [], 0.0, 0.0
    for _, obs in data.iterrows():
        if pd.isna(obs["temperature_celsius"]):
            raise ValueError(f"Missing temperature at {obs['date']:%Y-%m-%d}")
        events = treatment_events(obs, cfg)
        effective = [e for e in events if has_effect(e)]
        coverage = max((e["coverage"] for e in effective), default=0.0)
        delta = min((e["delta_tgc"] for e in effective), default=0.0)
        rows.append(dict(date=obs["date"], state_date=obs["date"] + pd.Timedelta(days=7),
                         temperature_c=float(obs["temperature_celsius"]), treatment_count=len(events),
                         treatment_methods=" | ".join(e["method"] for e in events),
                         treatment_categories=" | ".join(e["category"] for e in events),
                         treatment_coverage=coverage,
                         fasting_days=max((e["fasting_days"] for e in effective), default=0.0),
                         post_coverage=post_coverage, post_delta_tgc=post_delta,
                         treatment_mortality_rate=treatment_mortality_probability(events, cfg)))
        post_coverage, post_delta = coverage, delta  # this week's treatment slows next week's growth
    weeks = pd.DataFrame(rows)
    weeks["baseline_mortality_rate"] = baseline_weekly_mortality(cfg)
    return weeks
