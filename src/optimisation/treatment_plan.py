"""User-edited treatment plans: week-by-week overrides of each strategy's schedule.

A plan is written by the report (lice-treatment grid) and read by
`run_optimisation.py --treatments plan.json`:

    {"site": "naveide", "cycle": 5, "name": "my_plan",
     "changes": [{"strategy": "conventional_matched", "stage": "full_cycle", "week": 23,
                  "type": "thermal", "coverage": "partial"}, ...]}

week counts from 1 at stocking. stage is "full_cycle" for single-stage strategies and
"nursery" (phase 1) or "growout" (phase 2) for staged ones. type is "none" (remove the
week's treatments) or a treatment category of the biology; coverage is "partial"
(reported as "parts of the site", 50 %) or "full" (the whole site).

An override is written into the same report fields the biology reads (method, scope and
product), after each strategy's own rule has been applied, so fasting, the post-treatment
growth loss, treatment mortality and the treatment cost all follow from the unchanged
engine. Unedited weeks keep the strategy's schedule.
"""
import json
import re
from pathlib import Path

from aquaculture_model.treatments import aggregate_treatment_effect, treatment_events

# Report fields that make the parser return each category (aquaculture_model.treatments).
TYPES = {
    "mechanical": ("mekanisk behandling", ""),
    "thermal": ("termisk behandling", ""),
    "freshwater": ("ferskvannsbehandling", ""),
    "hydrogen_peroxide": ("badebehandling", "Hydrogenperoksid"),
    "medicinal": ("badebehandling", "Azamethiphos"),
}
COVERAGE = {"partial": "Omfang: deler av lokaliteten", "full": "Omfang: hele lokaliteten"}
FIELDS = ["intervention_methods", "intervention_notes", "intervention_products", "intervention_action_types"]


def load(path):
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("site", "cycle", "changes"):
        if key not in plan:
            raise ValueError(f"Treatment plan {path}: missing '{key}'")
    plan["name"] = scenario_name(plan.get("name") or Path(path).stem)
    return plan


def scenario_name(text):
    name = re.sub(r"[^a-z0-9_]+", "_", str(text).lower()).strip("_")
    if not name:
        raise ValueError("Scenario name must contain letters or digits")
    return name


def frames(prepared_data, staged):
    """[(stage, weekly frame)] of one strategy's prepared input."""
    return [("nursery", prepared_data[0]), ("growout", prepared_data[1])] if staged else [("full_cycle", prepared_data)]


def apply(prepared, staged, plan):
    """Copy of `prepared` ({sid: (data, audit)}) with the plan's overrides."""
    out = {sid: (tuple(f.copy() for f in data) if staged[sid] else data.copy(), audit)
           for sid, (data, audit) in prepared.items()}
    for n, ch in enumerate(plan["changes"], 1):
        sid, stage, week, kind = ch.get("strategy"), ch.get("stage"), ch.get("week"), ch.get("type")
        where = f"treatment plan change {n}"
        if sid not in out:
            raise ValueError(f"{where}: unknown strategy {sid!r}")
        by_stage = dict(frames(out[sid][0], staged[sid]))
        if stage not in by_stage:
            raise ValueError(f"{where}: stage must be one of {sorted(by_stage)} for {sid}")
        frame = by_stage[stage]
        if not isinstance(week, int) or not 1 <= week <= len(frame):
            raise ValueError(f"{where}: week must be 1-{len(frame)}")
        if kind != "none" and kind not in TYPES:
            raise ValueError(f"{where}: type must be 'none' or one of {sorted(TYPES)}")
        if kind != "none" and ch.get("coverage") not in COVERAGE:
            raise ValueError(f"{where}: coverage must be one of {sorted(COVERAGE)}")
        row = week - 1
        for field in FIELDS:
            frame.iloc[row, frame.columns.get_loc(field)] = ""
        frame.iloc[row, frame.columns.get_loc("intervention_count")] = 0 if kind == "none" else 1
        if kind != "none":
            method, product = TYPES[kind]
            frame.iloc[row, frame.columns.get_loc("intervention_methods")] = method
            frame.iloc[row, frame.columns.get_loc("intervention_notes")] = COVERAGE[ch["coverage"]]
            frame.iloc[row, frame.columns.get_loc("intervention_products")] = product
    return out


def schedules(prepared, staged, cfg):
    """{sid: {stage: [{week, types, coverage}]}}: every week with a treatment in the input,
    as the biology reads it (before a rule decides when the cohort is harvested)."""
    out = {}
    for sid, (data, _) in prepared.items():
        out[sid] = {}
        for stage, frame in frames(data, staged[sid]):
            weeks = []
            for i, (_, row) in enumerate(frame.iterrows(), 1):
                events = treatment_events(row, cfg)
                if events:
                    weeks.append(dict(week=i, types=[e["mortality_category"] for e in events],
                                      coverage=round(aggregate_treatment_effect(events, cfg)["coverage"], 3)))
            out[sid][stage] = weeks
    return out
