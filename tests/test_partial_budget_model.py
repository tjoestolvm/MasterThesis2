from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from aquaculture_model import ModelConfig
from aquaculture_model.cage_harvest import harvest_fasting
from partial_budget_model import library, threshold
from partial_budget_model.engine import borrowed, model_changes


def weekly(site, start, statuses, treated=()):
    dates = pd.date_range(start, periods=len(statuses), freq="7D")
    return pd.DataFrame(dict(
        locality_id=site, locality_name=f"S{site}", production_area_code=3, date=dates,
        is_fallow=statuses, intervention_count=[1 if i in treated else 0 for i in range(len(statuses))],
        intervention_action_types="", intervention_methods=["mekanisk behandling" if i in treated else "" for i in range(len(statuses))],
        intervention_products="", intervention_notes=["Omfang: hele lokaliteten" if i in treated else "" for i in range(len(statuses))]))


def test_complete_cycles_only():
    # site 1: fallow, 50 fish weeks, fallow -> one complete cycle with 2 treatment weeks
    a = weekly(1, "2019-01-07", [True] * 3 + [False] * 50 + [True] * 3, treated={5, 20})
    # site 2: fish from the first week (cut by the export start) -> left out
    b = weekly(2, "2019-01-07", [False] * 50 + [True] * 6)
    # site 3: too short a run
    c = weekly(3, "2019-01-07", [True] * 3 + [False] * 10 + [True] * 43)
    table, weeks = library.cycles(pd.concat([a, b, c], ignore_index=True), 40, 110, 2018)
    assert list(table.site) == [1]
    row = table.iloc[0]
    assert row.weeks == 50 and row.treatment_weeks == 2
    assert weeks[row.cycle_id].intervention_count.sum() == 2


def test_matching_uses_season_not_year():
    table = pd.DataFrame(dict(cycle_id=["a", "b", "c"], production_area=[3, 3, 4],
                              stocked=pd.to_datetime(["2019-09-02", "2021-03-01", "2019-09-02"]),
                              treatment_weeks=[5, 6, 7]))
    m = library.matching(table, 3, pd.Timestamp("2023-09-11"), 8)
    assert list(m.cycle_id) == ["a"]


def test_borrowed_weeks_follow_stocking_and_repeat_seasonally():
    active = pd.DataFrame(dict(date=pd.date_range("2022-09-05", periods=60, freq="7D"),
                               intervention_count=0, intervention_action_types="", intervention_methods="",
                               intervention_products="", intervention_notes=""))
    frame = pd.DataFrame(dict(intervention_count=[0] * 55, intervention_action_types="",
                              intervention_methods=[""] * 55, intervention_products="", intervention_notes=""))
    frame.loc[3, ["intervention_count", "intervention_methods"]] = [1, "termisk behandling"]
    out = borrowed(active, frame)
    assert out.loc[3, "intervention_methods"] == "termisk behandling"
    # Week 56 (index 55) lies past the borrowed cycle: it repeats week index 3 (52 weeks earlier).
    assert out.loc[55, "intervention_methods"] == "termisk behandling"
    assert out.intervention_count.sum() == 2


def test_harvest_fasting_in_degree_days_is_capped_at_a_week():
    cfg = replace(ModelConfig(), harvest_fasting_degree_days=50)
    assert harvest_fasting(cfg, 10) == pytest.approx(5)
    assert harvest_fasting(cfg, 5) == 7
    assert harvest_fasting(ModelConfig(), 10) == ModelConfig().harvest_fasting_days


def test_monthly_mortality_is_compounded_over_the_reference_period():
    changes = model_changes({"_comment": "x", "baseline_monthly_mortality": 0.00448})
    assert "_comment" not in changes
    assert changes["baseline_cycle_mortality"] == pytest.approx(0.077, abs=0.001)


def test_break_even_burden_is_where_the_fitted_line_crosses_zero():
    x = np.linspace(2, 20, 40)
    y = 6 - 0.5 * x + np.random.default_rng(0).normal(0, 0.2, x.size)
    t = threshold.break_even(x, y, draws=300)
    assert t["burden"] == pytest.approx(12, abs=0.5)
    assert t["lo"] < t["burden"] < t["hi"] and t["falling_share"] == 1
    assert threshold.break_even(x, 1 + 0.1 * x, draws=50)["burden"] is None


def test_burden_translates_to_the_characteristic_of_a_typical_site():
    model = {"burden_at_median": 6.9, "characteristics": {"temperature": {"median": 9.6, "rate_ratio": 1.165}}}
    assert threshold.characteristic(6.9, model, "temperature") == pytest.approx(9.6)
    t = threshold.characteristic(9.0, model, "temperature")
    assert threshold.expected_burden(t, model, "temperature") == pytest.approx(9.0)
