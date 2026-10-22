from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from aquaculture_model import ModelConfig, run_simulation, detect_cycles, validate_cycles
from aquaculture_model.constraints import validate_initial_conditions, constraint_status
from aquaculture_model.growth import tgc_weight_next
from aquaculture_model.table_growth import weekly_table_growth
from aquaculture_model.io import load_site_data
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.treatments import _coverage_from_note, treatment_events, aggregate_treatment_effect

ROOT = Path(__file__).resolve().parents[1]


def weekly(states, temperature=10):
    return pd.DataFrame({
        "date": pd.date_range("2020-01-06", periods=len(states), freq="7D"),
        "is_fallow_clean": states,
        "temperature_celsius": temperature,
        "intervention_count": 0,
    })


def test_tgc_calculation_and_cap():
    assert tgc_weight_next(1000, 10, 2.5, 14) == pytest.approx(10.175 ** 3)
    assert tgc_weight_next(1000, 20, 2.5, 14) == tgc_weight_next(1000, 14, 2.5, 14)
    assert tgc_weight_next(1000, 0, 2.5, 14) == pytest.approx(1000)


def test_zero_growth_preserves_weight_exactly():
    assert tgc_weight_next(512, 0, 2.5, 14) == 512
    assert tgc_weight_next(512, 10, 0, 14) == 512


def test_runtime_fish_per_cage_boundary():
    cfg = ModelConfig()
    assert constraint_status(1_600_000, 150, cfg)["fish_count_ok"]
    assert not constraint_status(1_600_001, 150, cfg)["fish_count_ok"]


@pytest.mark.parametrize("note, expected", [
    ("Omfang: hele lokaliteten", 1),
    ("deler av lokaliteten; Antall merder: 2", .25),
    ("Antall merder: 20", 1), ("Antall merder: 0", 0),
    ("deler av lokaliteten", .5), ("unknown", .5),  # unknown scope: part of the site (2026-10-20)
])
def test_coverage(note, expected):
    assert _coverage_from_note(note, ModelConfig()) == expected


def test_multiple_treatments_keep_records_and_max_overlap():
    cfg = ModelConfig()
    events = treatment_events(pd.Series({
        "intervention_count": 3,
        "intervention_methods": "termisk behandling | mekanisk behandling",
        "intervention_notes": "Antall merder: 2 | hele lokaliteten",
    }), cfg)
    assert len(events) == 3
    effect = aggregate_treatment_effect(events, cfg)
    assert effect["coverage"] == 1
    assert effect["post_delta_tgc"] == cfg.delta_tgc_thermal
    assert effect["fasting_days"] == cfg.fasting_days_thermal
    # Third event has no scope: counted as part of the site (user decision 2026-10-20).
    assert events[-1]["coverage"] == cfg.partial_site_coverage and events[-1]["assumed_coverage"]


@pytest.mark.parametrize("method,effect", [
    ("termisk behandling", "thermal"), ("mekanisk behandling", "mechanical"),
    ("ferskvannsbehandling", "freshwater"), ("badebehandling", "bath"),
])
def test_treatment_growth_penalty_and_one_week_carryover(method, effect):
    cfg = ModelConfig()
    delta, fasting = getattr(cfg, f"delta_tgc_{effect}"), getattr(cfg, f"fasting_days_{effect}")
    data = weekly([False] * 3)
    data.loc[0, "intervention_count"] = 1
    data.loc[0, "intervention_methods"] = method
    data.loc[0, "intervention_notes"] = "Antall merder: 4"
    result = run_simulation(data, cfg)
    first = result.iloc[0]
    assert first.actual_gain_g == pytest.approx(first.potential_gain_g * (1 - .5 * fasting / 7))
    second = result.iloc[1]
    penalized = weekly_table_growth(second.weight_start_g, second.temperature_c, cfg, rate_factor=(cfg.tgc_base + delta) / cfg.tgc_base)[0]
    reference = weekly_table_growth(second.weight_start_g, second.temperature_c, cfg)[0]
    assert second.actual_gain_g == pytest.approx(second.potential_gain_g * (.5 + .5 * penalized/reference))
    assert result.iloc[2].actual_gain_g == result.iloc[2].potential_gain_g


@pytest.mark.parametrize("profile", ["constant", "smooth_u"])
def test_baseline_mortality_calibration(profile):
    cfg = replace(ModelConfig(), mortality_profile=profile)
    rates = [baseline_weekly_mortality(i, cfg) for i in range(78)]
    assert np.prod(1 - np.array(rates)) == pytest.approx(1 - cfg.baseline_cycle_mortality, abs=1e-12)
    assert baseline_weekly_mortality(100, cfg) == rates[-1]


@pytest.mark.parametrize("changes,match", [
    ({"initial_fish": 1_600_001}, "fish per cage"),
    ({"cage_volume_m3": 100}, "density"),
    ({"site_mab_kg": 100_000}, "MAB"),
])
def test_initial_constraints(changes, match):
    with pytest.raises(ValueError, match=match):
        validate_initial_conditions(replace(ModelConfig(), **changes))


def test_initial_constraint_equality_allowed():
    validate_initial_conditions(replace(ModelConfig(), initial_fish=1_600_000))
    cfg = ModelConfig()
    biomass = cfg.initial_fish * cfg.initial_weight_g / 1000
    validate_initial_conditions(replace(cfg, site_mab_kg=biomass))
    validate_initial_conditions(replace(cfg, max_density_kg_m3=biomass / cfg.cages / cfg.cage_volume_m3))


@pytest.mark.parametrize("changes,flag", [
    ({"site_mab_kg": 105_000}, "mab_ok"),
    ({"max_density_kg_m3": .22}, "density_ok"),
])
def test_runtime_constraints_and_continuation(changes, flag):
    cfg = replace(ModelConfig(), **changes)
    data = weekly([False] * 3)
    stopped = run_simulation(data, cfg)
    continued = run_simulation(data, cfg, stop_at_constraint=False)
    assert len(stopped) == 1
    assert not stopped.iloc[-1][flag]
    assert len(continued) == 3


def test_harvest_threshold_and_continuation():
    cfg = replace(ModelConfig(), initial_weight_g=4990, initial_fish=100)
    data = weekly([False] * 3)
    stopped = run_simulation(data, cfg)
    continued = run_simulation(data, cfg, stop_at_harvest=False)
    assert len(stopped) == 1 and stopped.iloc[0].harvest_reached
    assert stopped.iloc[0].weight_end_g >= 5000
    assert len(continued) == 3
    assert continued.iloc[-1].weight_end_g > stopped.iloc[-1].weight_end_g


def test_harvest_exact_boundary():
    cfg = replace(ModelConfig(), harvest_weight_g=512)
    assert constraint_status(100, 512, cfg)['harvest_reached']
    assert not constraint_status(100, 511, cfg)['harvest_reached']


def test_feed_uses_start_fish_and_fcr():
    cfg = ModelConfig()
    result = run_simulation(weekly([False] * 4), cfg)
    from aquaculture_model.table_growth import fcr_at
    fcr = fcr_at((result.weight_start_g + result.weight_end_g).to_numpy() / 2, cfg)
    np.testing.assert_allclose(result.feed_kg, result.fish_start * result.actual_gain_g / 1000 * fcr)
    assert (0.81 <= fcr).all() and (fcr <= 1.35).all()


def test_cycle_detection_censoring_and_unknowns():
    cycles = detect_cycles(weekly([False, True, False, False, True, False, None, False]))
    assert cycles.complete_cycle.tolist() == [False, True, False, False]
    assert cycles.active_weeks_observed.tolist() == [1, 2, 1, 1]
    assert cycles.iloc[1].observed_fallow_start == pd.Timestamp("2020-02-03")


@pytest.mark.parametrize("missing", [0, 2, 4])
def test_missing_week_cannot_make_complete_cycle(missing):
    data = weekly([True, False, False, False, True]).drop(index=missing)
    assert not detect_cycles(data).complete_cycle.any()


def test_empty_and_all_fallow():
    for data in [weekly([]), weekly([True, True]), weekly([None, None])]:
        assert detect_cycles(data).empty
        result, summary = validate_cycles(data, ModelConfig())
        assert result.empty and summary.empty
        assert "modeled_5kg_date" in summary.columns


def test_duplicate_dates_rejected():
    data = weekly([True, False, True])
    with pytest.raises(ValueError, match="unique"):
        detect_cycles(pd.concat([data, data]))


def test_validation_dates_and_full_observed_state():
    cfg = replace(ModelConfig(), initial_weight_g=4990, initial_fish=100)
    data = weekly([True, False, False, False, True])
    result, summary = validate_cycles(data, cfg)
    s = summary.iloc[0]
    assert len(result) == 3
    assert s.modeled_5kg_date == data.iloc[2].date
    assert s.observed_cycle_length_weeks == 3
    assert s.harvest_error_weeks == -2
    assert result.iloc[-1].state_date == s.observed_fallow_start
    assert s.mean_weight_at_observed_fallow_kg == result.iloc[-1].weight_end_g / 1000
    assert s.cumulative_feed_kg == result.feed_kg.sum()
    assert s.final_fish_count == result.iloc[-1].fish_end


def test_validation_unreached_threshold_is_not_a_stop_date():
    result, summary = validate_cycles(weekly([True, False, True]), ModelConfig())
    assert pd.isna(summary.iloc[0].modeled_5kg_date)
    assert pd.isna(summary.iloc[0].harvest_error_weeks)


def test_validation_mab_and_treatment_totals_after_crossing():
    cfg = replace(ModelConfig(), site_mab_kg=105_000)
    data = weekly([True, False, False, False, True])
    data.loc[2, "intervention_count"] = 2
    data.loc[2, "intervention_methods"] = "termisk | mekanisk"
    data.loc[2, "intervention_notes"] = "Antall merder: 2 | Antall merder: 4"
    result, summary = validate_cycles(data, cfg)
    s = summary.iloc[0]
    assert s.first_MAB_violation_date == data.iloc[2].date
    assert s.MAB_violation_week_count == 3
    assert s.treatment_event_count == 2
    assert s.treatment_week_count == 1
    assert s.treatment_weighted_exposure == .5


@pytest.fixture(scope="module")
def site():
    return load_site_data(ROOT / "data/lusekoordinering/naveide_timeseries.csv", 11611)


def test_historical_cycles_and_shared_stocking(site):
    result, summary = validate_cycles(site, ModelConfig())
    assert summary.cycle_id.tolist() == [2, 3, 4, 5]
    assert summary.observed_cycle_length_weeks.tolist() == [53, 69, 64, 83]
    assert len(result) == 269
    for _, group in result.groupby("cycle_id"):
        assert group.iloc[0].fish_start == 690_000
        assert group.iloc[0].weight_start_g == 150
        assert group.iloc[0].post_effect_from_previous_week_coverage == 0


def test_compatibility_replay_matches_shared_engine_prefix(site):
    from naveide_model.model import run_multiple_cycles
    cfg = ModelConfig()
    actual, _ = run_multiple_cycles(site, cfg)
    diagnostic, _ = validate_cycles(site, cfg)
    prefix = diagnostic.merge(actual[['cycle_id', 'week_index']], on=['cycle_id', 'week_index'])
    assert_frame_equal(prefix[actual.columns], actual, check_exact=False, rtol=1e-13, atol=1e-10)


def test_loader_duplicate_and_interpolation_flags(tmp_path):
    path = tmp_path / "data.csv"
    pd.DataFrame({
        "locality_id": [11611] * 4,
        "week_label": ["2020-01-06", "2020-01-13", "2020-01-13", "2020-01-20"],
        "temperature_celsius": [8, None, None, 12],
        "is_fallow": [True, None, False, True],
        "intervention_count": [0, 0, 0, 0],
    }).to_csv(path, sep=";", index=False)
    data = load_site_data(path, 11611)
    assert len(data) == 3
    assert data.temperature_celsius.tolist() == [8, 10, 12]
    assert data.temperature_observed.tolist() == [True, False, True]
    assert data.is_fallow_clean.tolist() == [True, False, True]
