from dataclasses import replace
from pathlib import Path
import json

import numpy as np
import pandas as pd
import pytest

from aquaculture_model import ModelConfig, run_cohort, detect_cycles
from aquaculture_model.cohort import check_stocking
from aquaculture_model.growth import potential_gain
from aquaculture_model.io import load_site_data
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.treatments import _coverage, treatment_events, weekly_treatments

ROOT = Path(__file__).resolve().parents[1]


def weekly(states, temperature=10):
    return pd.DataFrame({
        "date": pd.date_range("2020-01-06", periods=len(states), freq="7D"),
        "is_fallow_clean": states,
        "temperature_celsius": temperature,
        "intervention_count": 0,
    })


@pytest.mark.parametrize("note, expected", [
    ("Omfang: hele lokaliteten", 1),
    ("deler av lokaliteten; Antall merder: 2", .25),
    ("Antall merder: 20", 1), ("Antall merder: 0", 0),
    ("deler av lokaliteten", .30437), ("unknown", 0),
])
def test_coverage(note, expected):
    assert _coverage(note, ModelConfig()) == expected


def test_multiple_treatments_keep_records_and_max_overlap():
    cfg = ModelConfig()
    data = weekly([False] * 2)
    data["intervention_methods"] = ["termisk behandling | mekanisk behandling", ""]
    data["intervention_notes"] = ["Antall merder: 2 | hele lokaliteten", ""]
    data.loc[0, "intervention_count"] = 3
    events = treatment_events(data.iloc[0], cfg)
    assert len(events) == 3 and events[-1]["coverage"] == 0
    weeks = weekly_treatments(data, cfg)
    assert weeks.treatment_count.tolist() == [3, 0]
    assert weeks.treatment_coverage.iloc[0] == 1
    assert weeks.fasting_days.iloc[0] == cfg.fasting_days_thermal
    assert weeks.post_delta_tgc.iloc[1] == cfg.delta_tgc_thermal and weeks.post_coverage.iloc[1] == 1


def test_records_without_effect_add_no_coverage():
    """A whole-site in-feed record and an unrecognised record do not lift a 2-cage thermal week to the whole cohort."""
    cfg = ModelConfig()
    data = weekly([False] * 3)
    data["intervention_methods"] = ["fôrbehandling | termisk behandling | medikamentell", "fôrbehandling", ""]
    data["intervention_notes"] = ["hele lokaliteten | Antall merder: 2 | hele lokaliteten", "hele lokaliteten", ""]
    data["intervention_count"] = [3, 1, 0]
    weeks = weekly_treatments(data, cfg)
    assert weeks.treatment_coverage.tolist() == [2 / cfg.site_cages, 0, 0]
    assert weeks.fasting_days.tolist() == [cfg.fasting_days_thermal, 0, 0]
    assert weeks.post_coverage.iloc[1] == 2 / cfg.site_cages and weeks.post_delta_tgc.iloc[1] == cfg.delta_tgc_thermal
    assert weeks.treatment_count.tolist() == [3, 1, 0]  # the records are kept, only their coverage is ignored


@pytest.mark.parametrize("method,effect", [
    ("termisk behandling", "thermal"), ("mekanisk behandling", "mechanical"),
    ("ferskvannsbehandling", "freshwater"), ("badebehandling", "bath"),
])
def test_treatment_growth_penalty_and_one_week_carryover(method, effect):
    cfg = ModelConfig()
    delta, fasting = getattr(cfg, f"delta_tgc_{effect}"), getattr(cfg, f"fasting_days_{effect}")
    data = weekly([False] * 3)
    data.loc[0, "intervention_count"] = 1
    data["intervention_methods"] = [method, "", ""]
    data["intervention_notes"] = ["Antall merder: 4", "", ""]
    result, _ = run_cohort(data, cfg)
    gain = result.weight_end_g - result.weight_start_g
    potential = [potential_gain(w, 10, cfg)[0] for w in result.weight_start_g]
    assert gain[0] == pytest.approx(potential[0] * (1 - .5 * fasting / 7))
    # half the cohort treated last week loses -delta / tgc_base of its growth
    assert gain[1] == pytest.approx(potential[1] * (1 - .5 * -delta / cfg.tgc_base))
    assert gain[2] == pytest.approx(potential[2])


def test_unidentified_bath_takes_the_medicinal_growth_loss():
    cfg = ModelConfig()
    assert cfg.delta_tgc_bath == cfg.delta_tgc_medicinal


def test_baseline_mortality_calibration():
    cfg = ModelConfig()
    assert (1 - baseline_weekly_mortality(cfg)) ** 78 == pytest.approx(1 - cfg.baseline_cycle_mortality, abs=1e-12)
    assert cfg.baseline_cycle_mortality == pytest.approx(1 - (1 - 0.00448) ** (78 * 7 / (365.25 / 12)))


@pytest.mark.parametrize("changes,match", [
    ({"initial_fish": 400_001}, "fish per cage"),  # stocked in two cages
    ({"cage_volume_m3": 100}, "density"),
    ({"site_mab_kg": 50_000}, "site limit"),
])
def test_initial_constraints(changes, match):
    with pytest.raises(ValueError, match=match):
        check_stocking(replace(ModelConfig(), **changes))


def test_initial_constraint_equality_allowed():
    check_stocking(replace(ModelConfig(), initial_fish=400_000))
    cfg = ModelConfig()
    biomass = cfg.initial_fish * cfg.initial_weight_g / 1000
    check_stocking(replace(cfg, site_mab_kg=biomass))
    check_stocking(replace(cfg, max_density_kg_m3=biomass / cfg.stocked_cages / cfg.cage_volume_m3))


def test_feed_uses_start_fish_and_fcr():
    cfg = ModelConfig()
    result, _ = run_cohort(weekly([False] * 4), cfg)
    growth_kg = result.fish_start * (result.weight_end_g - result.weight_start_g) / 1000
    np.testing.assert_allclose(result.feed_kg, growth_kg * cfg.fcr)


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


def test_loader_keeps_most_informative_duplicate(tmp_path):
    path = tmp_path / "data.csv"
    pd.DataFrame({
        "locality_id": [11611] * 4,
        "week_label": ["2020-01-06", "2020-01-13", "2020-01-13", "2020-01-20"],
        "temperature_celsius": [8, None, None, 12],
        "is_fallow": [True, None, False, True],
        "intervention_count": [0, 0, 0, 0],
        "intervention_methods": None, "intervention_notes": None,
        "intervention_products": None, "intervention_action_types": None,
    }).to_csv(path, sep=";", index=False)
    data = load_site_data(path, 11611)
    assert len(data) == 3
    assert data.is_fallow_clean.tolist() == [True, False, True]
    assert data.temperature_celsius.isna().tolist() == [False, True, False]  # not interpolated
    assert data.intervention_methods.eq("").all()


@pytest.mark.skipif(not (ROOT / "data/sites/treatment_averages.json").exists(), reason="run build_site_inputs.py first")
def test_average_treatments_match_treatment_averages_json():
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
    data = weekly([False] * 2).assign(intervention_methods="termisk", intervention_notes="hele lokaliteten",
                                      intervention_count=[1, 2])
    assert len(treatment_events(data.iloc[1], cfg)) == 2
    weeks = weekly_treatments(data, cfg)
    for column in ("treatment_coverage", "fasting_days", "treatment_mortality_rate"):
        assert weeks[column].iloc[0] == weeks[column].iloc[1]


def test_national_average_treatment():
    cfg = ModelConfig()
    event, = treatment_events(pd.Series({"intervention_count": 1, "intervention_methods": "national_average",
                                         "intervention_notes": "national_average"}), cfg)
    assert event["method"] == event["category"] == "national_average"
    assert event["coverage"] == cfg.national_average_coverage
    assert event["fasting_days"] == cfg.fasting_days_national_average


def test_cage_count_without_site_positions_counts_as_part_of_site():
    row = pd.Series({"intervention_count": 1, "intervention_methods": "termisk behandling",
                     "intervention_notes": "Omfang: deler av lokaliteten; Antall merder: 3"})
    known, = treatment_events(row, ModelConfig(site_cages=12))
    unknown, = treatment_events(row, ModelConfig(site_cages=None))
    assert known["coverage"] == pytest.approx(3 / 12)
    assert unknown["coverage"] == ModelConfig().partial_site_coverage
