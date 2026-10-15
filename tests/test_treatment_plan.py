"""User treatment plans: overrides are read back by the biology as the intended type and scope."""
import pandas as pd
import pytest

from aquaculture_model import ModelConfig
from aquaculture_model.treatments import aggregate_treatment_effect, treatment_events
from optimisation import treatment_plan as tp

CFG = ModelConfig()


def frame(weeks=6):
    f = pd.DataFrame(dict(date=pd.date_range("2022-01-03", periods=weeks, freq="7D"), intervention_count=0,
                          intervention_methods="", intervention_notes="", intervention_products="",
                          intervention_action_types=""))
    f.loc[2, ["intervention_count", "intervention_methods", "intervention_notes"]] = [1, "mekanisk behandling",
                                                                                      "Omfang: deler av lokaliteten"]
    return f


def prepared():
    return {"open": (frame(), pd.DataFrame()), "staged": ((frame(), frame()), pd.DataFrame())}


STAGED = {"open": False, "staged": True}


def plan(*changes):
    return dict(site="x", cycle=1, name="t", changes=list(changes))


@pytest.mark.parametrize("kind", tp.TYPES)
@pytest.mark.parametrize("coverage,share", [("partial", CFG.partial_site_coverage), ("full", 1.0)])
def test_every_type_and_scope_is_read_back_by_the_biology(kind, coverage, share):
    out = tp.apply(prepared(), STAGED, plan(dict(strategy="open", stage="full_cycle", week=5, type=kind, coverage=coverage)))
    events = treatment_events(out["open"][0].iloc[4], CFG)
    assert [e["mortality_category"] for e in events] == [kind]
    assert aggregate_treatment_effect(events, CFG)["coverage"] == pytest.approx(share)


def test_none_removes_a_treatment_and_other_weeks_and_inputs_are_untouched():
    base = prepared()
    out = tp.apply(base, STAGED, plan(dict(strategy="open", stage="full_cycle", week=3, type="none")))
    assert treatment_events(out["open"][0].iloc[2], CFG) == []
    assert treatment_events(base["open"][0].iloc[2], CFG)        # the input is not modified
    assert out["staged"][0][0].equals(base["staged"][0][0])


def test_staged_changes_apply_to_one_stage():
    out = tp.apply(prepared(), STAGED, plan(dict(strategy="staged", stage="growout", week=1, type="thermal", coverage="full")))
    assert treatment_events(out["staged"][0][1].iloc[0], CFG)[0]["mortality_category"] == "thermal"
    assert treatment_events(out["staged"][0][0].iloc[0], CFG) == []
    sched = tp.schedules(out, STAGED, CFG)
    assert [w["week"] for w in sched["staged"]["growout"]] == [1, 3]
    assert sched["staged"]["growout"][0] == dict(week=1, types=["thermal"], coverage=1.0)


@pytest.mark.parametrize("bad", [dict(strategy="nope"), dict(stage="growout"), dict(week=0), dict(week=7),
                                 dict(type="laser"), dict(coverage="most")])
def test_invalid_changes_are_rejected(bad):
    change = dict(strategy="open", stage="full_cycle", week=2, type="thermal", coverage="partial") | bad
    with pytest.raises(ValueError):
        tp.apply(prepared(), STAGED, plan(change))


def test_scenario_names_are_safe_folder_names():
    assert tp.scenario_name("Mitt scenario: høst 2023!") == "mitt_scenario_h_st_2023"
    with pytest.raises(ValueError):
        tp.scenario_name("!!!")
