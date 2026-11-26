from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_cohort
from aquaculture_model.cohort import check_stocking
from aquaculture_model.growth import potential_gain
from aquaculture_model.mortality import baseline_weekly_mortality
from production_strategies.base import StrategyConfig
from production_strategies.semi_closed import prepare

ROOT = Path(__file__).resolve().parents[1]
STRATEGIES = json.loads((ROOT / "config/scenarios/strategies.json").read_text())


def semi(**changes):
    """The semi-closed strategy of config/scenarios/strategies.json, at the fixture's depths (1-2 m)."""
    settings = next(s for s in STRATEGIES if s["technology"] == "semi_closed")
    settings = {k: v for k, v in settings.items() if not k.startswith("_")}
    return StrategyConfig(**{**settings, "depth_min_m": 1, "depth_max_m": 2, **changes})


def test_strategy_file_unit():
    cfg = semi().model_config(ModelConfig())
    assert (cfg.cages, cfg.stocked_cages, cfg.max_fish_per_cage) == (1, 1, 400_000)
    assert (cfg.cage_volume_m3, cfg.max_density_kg_m3, cfg.baseline_cycle_mortality) == (60_000, 45, .02)
    check_stocking(cfg)  # the whole cohort of 400,000 smolts in one unit


def test_remove_all_effects_without_mutating_inputs(active, profile):
    before = active.copy(deep=True)
    clean, exposure = prepare(active, profile, semi(), ModelConfig())
    assert exposure == {} and clean.intervention_count.sum() == 0
    cfg = semi().model_config(ModelConfig())
    r, _ = run_cohort(clean, cfg)
    assert r.treatment_deaths.sum() == 0 and r.fasting_days.sum() == 0 and r.post_coverage.sum() == 0
    potential = [potential_gain(w, t, cfg)[0] for w, t in zip(r.weight_start_g, r.temperature_c)]
    np.testing.assert_allclose(r.weight_end_g - r.weight_start_g, potential)
    pd.testing.assert_frame_equal(active, before)


@pytest.mark.parametrize("method,note", [
    ("ferskvannsbehandling", "Omfang: deler av lokaliteten; Antall merder: 2"),
    ("fôrbehandling", "Omfang: deler av lokaliteten; Antall merder: 2"),
    ("annen behandling", "Omfang: deler av lokaliteten; Antall merder: 2"),
    ("ikke-medikamentell", "Omfang: deler av lokaliteten; Antall merder: 2"),
    ("termisk", "AGD"), ("ferskvannsbehandling", "Omfang: hele lokaliteten | AGD")])
def test_every_treatment_record_removed(active, profile, method, note):
    # No treatments of any kind in a semi-closed unit, freshwater (AGD) and in-feed included.
    active.loc[0, "intervention_methods"] = method
    active.loc[0, "intervention_notes"] = note
    data, _ = prepare(active, profile, semi(), ModelConfig())
    assert data.intervention_count.eq(0).all()
    for field in ("intervention_methods", "intervention_notes", "intervention_products", "intervention_action_types"):
        assert data[field].eq("").all()


def test_intake_is_single_depth_and_missing_day_rejected(active, profile):
    profile.loc[profile.depth.eq(2), "meanTemp"] = 12
    data, _ = prepare(active, profile, semi(depth_min_m=2), ModelConfig())
    assert (data.temperature_celsius == 12).all()
    first_days = profile.date.unique()[:3]
    with pytest.raises(ValueError, match="Incomplete"):
        prepare(active, profile[~profile.date.isin(first_days)], semi(depth_min_m=2), ModelConfig())


def test_only_declared_capacity_changes_and_site_limit_still_applies():
    base = ModelConfig()
    cfg = semi().model_config(base)
    assert cfg == replace(base, cages=1, stocked_cages=1, max_fish_per_cage=400_000, cage_volume_m3=60_000,
                          max_density_kg_m3=45, baseline_cycle_mortality=.02)
    assert base.max_density_kg_m3 == 25
    # Stocking at exactly 45 kg/m3 is allowed (MAB held high to isolate density).
    at_limit = replace(cfg, site_mab_kg=1e9, initial_weight_g=45 * 60_000 * 1000 / cfg.initial_fish)
    check_stocking(at_limit)
    with pytest.raises(ValueError):
        check_stocking(replace(at_limit, initial_weight_g=at_limit.initial_weight_g + 1))
    with pytest.raises(ValueError, match="site limit"):
        check_stocking(replace(cfg, site_mab_kg=1))


@pytest.mark.parametrize("changes", [{"lice_exposure_power": .5}, {"technology": "closed"}])
def test_invalid_configuration_rejected(changes):
    with pytest.raises(ValueError):
        semi(**changes)


@pytest.mark.parametrize("value", [0.02, 0.10, 0.0])
def test_background_mortality_calibrates_over_shared_reference(value):
    cfg = semi(baseline_cycle_mortality=value).model_config(ModelConfig())
    survival = (1 - baseline_weekly_mortality(cfg)) ** cfg.mortality_reference_weeks
    assert survival == pytest.approx(1 - value, abs=1e-12)
    assert cfg.mortality_reference_weeks == 78
