from pathlib import Path
import json
import math
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_cohort
from aquaculture_model.growth import potential_gain
from aquaculture_model.io import load_site_data
from aquaculture_model.treatments import treatment_events
from production_strategies.base import StrategyConfig, weekly_depth_temperature
from production_strategies.submerged import prepare
from scenarios.runner import compare

ROOT = Path(__file__).resolve().parents[1]


def strategy(power=.5):
    # Lice density 0.25 at 2 m relative to 1 m: R = 0.25, so power 0.5 keeps every other
    # treatment week (1, 3, ...) and power 2 keeps the share 0.0625.
    return StrategyConfig("test", "submerged", 2, 2, lice_exposure_power=power,
                          lice_reference_depth_min_m=1, lice_reference_depth_max_m=1)


def test_depth_exposure_allows_at_most_two_missing_days_per_week(active, profile):
    profile.loc[profile.depth.eq(2), "meanTemp"] = 12
    assert weekly_depth_temperature(profile, active.date, 1, 2).tolist() == [11] * 4
    # A day missing at one depth is an incomplete day; the week is the mean of its complete days.
    assert weekly_depth_temperature(profile.iloc[1:], active.date, 1, 2).tolist() == [11] * 4
    first_days = profile.date.unique()[:3]
    with pytest.raises(ValueError, match="Incomplete"):
        weekly_depth_temperature(profile[~profile.date.isin(first_days)], active.date, 1, 2)
    with pytest.raises(ValueError, match="Duplicate"):
        weekly_depth_temperature(pd.concat([profile, profile.iloc[:1]]), active.date, 1, 2)


def test_lice_share_schedule_preserves_whole_weeks_and_source(active, profile):
    original = active.copy(deep=True)
    data, exposure = prepare(active, profile, strategy(), ModelConfig())
    assert exposure["retained_lice_share"] == pytest.approx(.5)
    assert data.intervention_count.tolist() == [1, 0, 0, 1]
    pd.testing.assert_frame_equal(active, original)
    for name in ["intervention_methods", "intervention_notes", "intervention_products", "intervention_action_types"]:
        assert data.loc[1, name] == ""


def test_removed_week_removes_all_three_biological_effects(active, profile):
    active.loc[1:, "intervention_count"] = 0
    active.loc[1:, ["intervention_methods", "intervention_notes"]] = ""
    data, _ = prepare(active, profile, strategy(2), ModelConfig())
    assert data.intervention_count.iloc[0] == 0
    treated, _ = run_cohort(active, ModelConfig())
    clean, _ = run_cohort(data, ModelConfig())
    assert clean.treatment_deaths.sum() == 0
    potential = [potential_gain(w, 10, ModelConfig())[0] for w in clean.weight_start_g]
    np.testing.assert_allclose(clean.weight_end_g - clean.weight_start_g, potential)
    assert treated.treatment_deaths.iloc[0] > 0
    assert treated.post_coverage.iloc[1] > 0
    assert clean.fish_end.iloc[-1] > treated.fish_end.iloc[-1]
    assert clean.weight_end_g.iloc[-1] > treated.weight_end_g.iloc[-1]


def test_freshwater_only_weeks_are_untouched(active, profile):
    active["intervention_methods"] = ["ferskvann", "ferskvann | ferskvann", "", "ferskvann"]
    data, _ = prepare(active, profile, strategy(2), ModelConfig())
    pd.testing.assert_frame_equal(data.drop(columns="temperature_celsius"),
                                  active.drop(columns="temperature_celsius"))


def test_removed_mixed_week_keeps_only_its_freshwater_record(active, profile):
    cfg = ModelConfig()
    active.loc[0, ["intervention_count", "intervention_methods", "intervention_notes", "intervention_products"]] = [
        2, "termisk | ferskvannsbehandling", "Antall merder: 2 | Antall merder: 3", "Hydrogenperoksid"]
    data, _ = prepare(active, profile, strategy(2), cfg)
    row = data.iloc[0]
    assert row.intervention_count == 1 and row.intervention_methods == "ferskvannsbehandling"
    assert row.intervention_notes == "Antall merder: 3" and row.intervention_products == ""
    event, = treatment_events(row, cfg)
    assert event["category"] == "freshwater" and event["coverage"] == 3 / cfg.site_cages


def test_average_method_weeks_keep_their_freshwater_part(profile):
    # Of n average weeks, round(n s) are kept; of the removed ones, round(removed f) stay as freshwater.
    cfg = ModelConfig()
    n = 20
    active = pd.DataFrame(dict(
        date=pd.date_range("2020-01-06", periods=n, freq="7D"), temperature_celsius=10, intervention_count=1,
        intervention_methods="ikke-medikamentell", intervention_notes="Antall merder: 4",
        intervention_products="", intervention_action_types="", beyond_observed_fallow=False))
    data, _ = prepare(active, profile, strategy(2), cfg)
    s, f = .25 ** 2, cfg.nonmedicinal_average_freshwater_share
    kept = math.floor(n * s + .5)
    as_freshwater = math.floor((n - kept) * f + .5)
    assert (kept, as_freshwater) == (1, 3)
    assert data.intervention_methods.value_counts().to_dict() == {
        "": n - kept - as_freshwater, "ferskvannsbehandling": as_freshwater, "ikke-medikamentell": kept}
    relabelled = data.loc[data.intervention_methods.eq("ferskvannsbehandling")]
    assert relabelled.intervention_notes.eq("Antall merder: 4").all() and relabelled.intervention_count.eq(1).all()
    assert data.loc[data.intervention_methods.eq(""), "intervention_count"].eq(0).all()


@pytest.fixture(scope="module")
def historical():
    site = load_site_data(ROOT / "tests/fixtures/naveide/naveide_timeseries.csv", 11611)
    profile = pd.read_csv(ROOT / "tests/fixtures/naveide/site_11611_raw.csv", parse_dates=["date"])
    strategies = [StrategyConfig(**x) for x in json.loads((ROOT / "config/scenarios/strategies.json").read_text())]
    return site, profile, strategies, compare(site, profile, ModelConfig(), strategies)


def test_historical_matched_periods_reference_and_mass_balance(historical):
    site, _, _, (summary, weekly) = historical
    # Cycles 2 and 3 lie before the PreventLice profile and are skipped.
    assert set(summary.cycle_id) == {4, 5}
    assert len(summary) == 6
    assert set(summary.scenario_id) == {"conventional", "submerged", "semi_closed"}
    losses = weekly.baseline_deaths + weekly.treatment_deaths + weekly.harvested_fish
    np.testing.assert_allclose(weekly.fish_start, weekly.fish_end + losses)
    for cycle in [4, 5]:
        rows = summary[summary.cycle_id.eq(cycle)].set_index("scenario_id")
        weeks = weekly.loc[weekly.cycle_id.eq(cycle)]
        # Reported treatment weeks within each strategy's run.
        reported = weeks.groupby("scenario_id").date.apply(
            lambda dates: site.loc[site.date.isin(dates), "intervention_count"].gt(0).sum())
        assert 0 < rows.loc["submerged", "retained_lice_share"] < 1
        assert rows.loc["conventional", "treatment_weeks_removed"] == 0
        assert rows.loc["semi_closed", "treatment_weeks_removed"] == reported["semi_closed"] > 0
        assert 0 < rows.loc["submerged", "treatment_weeks_removed"] < reported["submerged"]
        deaths = rows.cumulative_treatment_deaths
        assert deaths["submerged"] < deaths["conventional"]
        assert rows.loc["semi_closed", "cumulative_treatment_deaths"] == 0
        assert rows.observed_start_date.nunique() == 1  # matched periods


def test_cycle_without_profile_is_skipped_with_its_reason(historical):
    site, profile, strategies, _ = historical
    with pytest.raises(ValueError, match="cycle 2"):
        compare(site, profile, ModelConfig(), strategies, cycle_id=2)
    with pytest.raises(ValueError, match="No observed complete cycle"):
        compare(site, profile, ModelConfig(), strategies, cycle_id=999)
