from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from aquaculture_model import ModelConfig, run_simulation, detect_cycles
from aquaculture_model.constraints import validate_initial_conditions, constraint_status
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


def test_runtime_fish_per_cage_boundary():
    cfg = ModelConfig()
    assert constraint_status(800_000, 150, cfg)["fish_count_ok"]
    assert not constraint_status(800_001, 150, cfg)["fish_count_ok"]


@pytest.mark.parametrize("note, expected", [
    ("Omfang: hele lokaliteten", 1),
    ("deler av lokaliteten; Antall merder: 2", .25),
    ("Antall merder: 20", 1), ("Antall merder: 0", 0),
    ("deler av lokaliteten", .30437), ("unknown", 0),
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
    assert events[-1]["coverage"] == 0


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
    # half the cohort treated last week loses -delta / tgc_base of its growth
    assert second.actual_gain_g == pytest.approx(second.potential_gain_g * (1 - .5 * -delta / cfg.tgc_base))
    assert result.iloc[2].actual_gain_g == result.iloc[2].potential_gain_g


def test_baseline_mortality_calibration():
    cfg = ModelConfig()
    rates = [baseline_weekly_mortality(i, cfg) for i in range(78)]
    assert np.prod(1 - np.array(rates)) == pytest.approx(1 - cfg.baseline_cycle_mortality, abs=1e-12)
    assert baseline_weekly_mortality(100, cfg) == rates[-1]


@pytest.mark.parametrize("changes,match", [
    ({"initial_fish": 400_001}, "fish per cage"),  # stocked in two cages
    ({"cage_volume_m3": 100}, "density"),
    ({"site_mab_kg": 50_000}, "MAB"),
])
def test_initial_constraints(changes, match):
    with pytest.raises(ValueError, match=match):
        validate_initial_conditions(replace(ModelConfig(), **changes))


def test_initial_constraint_equality_allowed():
    validate_initial_conditions(replace(ModelConfig(), initial_fish=400_000))
    cfg = ModelConfig()
    biomass = cfg.initial_fish * cfg.initial_weight_g / 1000
    validate_initial_conditions(replace(cfg, site_mab_kg=biomass))
    validate_initial_conditions(replace(cfg, max_density_kg_m3=biomass / cfg.stocked_cages / cfg.cage_volume_m3))


@pytest.mark.parametrize("changes,flag", [
    ({"site_mab_kg": 61_000}, "mab_ok"),  # 60 t stocked
    ({"max_density_kg_m3": .25, "stocked_cages": 4}, "density_ok"),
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
    np.testing.assert_allclose(result.feed_kg, result.fish_start * result.actual_gain_g / 1000 * cfg.fcr)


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


def test_duplicate_dates_rejected():
    data = weekly([True, False, True])
    with pytest.raises(ValueError, match="unique"):
        detect_cycles(pd.concat([data, data]))


@pytest.fixture(scope="module")
def site():
    return load_site_data(ROOT / "tests/fixtures/naveide/naveide_timeseries.csv", 11611)


def test_historical_cycles(site):
    cycles = detect_cycles(site)
    complete = cycles.loc[cycles.complete_cycle]
    assert complete.cycle_id.tolist() == [2, 3, 4, 5]
    lengths = (complete.observed_fallow_start - complete.cycle_start).dt.days / 7
    assert lengths.tolist() == [53, 69, 64, 83]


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


def test_average_treatments_match_treatment_averages_json():
    import json
    averages = json.loads((ROOT / "data/sites/treatment_averages.json").read_text(encoding="utf-8"))
    cfg = ModelConfig()
    assert cfg.partial_site_coverage == pytest.approx(averages["partial_site_coverage"], rel=1e-4)
    for name in ("nonmedicinal_average", "national_average"):
        a = averages[name]
        assert getattr(cfg, f"fasting_days_{name}") == pytest.approx(a["fasting_days"], rel=1e-4)
        assert getattr(cfg, f"delta_tgc_{name}") == pytest.approx(a["delta_tgc"], rel=1e-4)
        assert getattr(cfg, f"mortality_daily_{name}") == pytest.approx(a["mortality_daily"], rel=1e-4)
        assert getattr(cfg, f"{name}_freshwater_share") == pytest.approx(a["freshwater_share"], rel=1e-4)
    assert cfg.national_average_coverage == pytest.approx(averages["national_average"]["coverage"], rel=1e-4)


@pytest.mark.parametrize("method,expected", [
    ("ikke-medikamentell", "nonmedicinal_average"), ("annen behandling", "nonmedicinal_average"),
    ("badebehandling", "bath"), ("medikamentell", "other"), ("fôrbehandling", "feed"),
])
def test_method_rules(method, expected):
    events = treatment_events(pd.Series({"intervention_count": 1, "intervention_methods": method,
                                         "intervention_notes": "hele lokaliteten"}), ModelConfig())
    assert events[0]["method"] == expected


def test_padded_empty_method_has_no_effect():
    cfg = ModelConfig()
    row = {"intervention_methods": "termisk", "intervention_notes": "hele lokaliteten"}
    one = treatment_events(pd.Series({**row, "intervention_count": 1}), cfg)
    padded = treatment_events(pd.Series({**row, "intervention_count": 2}), cfg)
    assert len(padded) == 2 and padded[1]["fasting_days"] == padded[1]["delta_tgc"] == 0
    effects = [aggregate_treatment_effect(e, cfg) for e in (one, padded)]
    for key in ("coverage", "fasting_days", "post_delta_tgc"):
        assert effects[0][key] == effects[1][key]


def test_national_average_treatment():
    cfg = ModelConfig()
    event, = treatment_events(pd.Series({"intervention_count": 1, "intervention_methods": "national_average",
                                         "intervention_notes": "national_average"}), cfg)
    assert event["method"] == event["mortality_category"] == "national_average"
    assert event["coverage"] == cfg.national_average_coverage
    assert event["fasting_days"] == cfg.fasting_days_national_average
