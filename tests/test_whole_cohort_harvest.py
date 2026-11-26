"""Whole-cohort target, fasting, splitting, capacity precedence and conservation."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_cohort, summarise
from aquaculture_model.cohort import harvest_fasting
from aquaculture_model.growth import potential_gain, growth_retention


def inputs(n=12, thermal_week=None):
    """n weeks at 10 C; a whole-site thermal treatment in `thermal_week`, if given."""
    x = pd.DataFrame(dict(date=pd.date_range("2024-01-01", periods=n, freq="7D"), temperature_celsius=10.,
                          intervention_count=0, intervention_methods="", intervention_notes=""))
    if thermal_week is not None:
        x.loc[thermal_week, ["intervention_count", "intervention_methods", "intervention_notes"]] = [
            1, "termisk", "hele lokaliteten"]
    return x


def config(**changes):
    values = dict(initial_fish=600, initial_weight_g=4900, cages=6)
    values.update(changes)
    values.setdefault("stocked_cages", values["cages"])  # no split unless a test asks for one
    values.setdefault("harvest_fasting_degree_days", None)  # fixed-day regression tests
    return replace(ModelConfig(), **values)


def run(data, cfg):
    weekly, status = run_cohort(data, cfg)
    return weekly, summarise(weekly, cfg.initial_fish, status)


def gain(weight, cfg, **effects):
    return potential_gain(weight, 10, cfg)[0] * growth_retention(cfg, **effects)


def assert_conserved(r):
    np.testing.assert_allclose(r.fish_start, r.fish_end + r.harvested_fish + r.baseline_deaths + r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_start_kg + r.biomass_growth_kg,
                               r.biomass_end_kg + r.mortality_biomass_kg + r.harvested_biomass_kg, atol=1e-9)


def test_fasting_candidate_defers_collection_without_repeated_fasting():
    cfg = config()
    unfasted, fasted = gain(4900, cfg), gain(4900, cfg, operation_fasting_days=3)
    assert 4900 + fasted < 5000 <= 4900 + unfasted
    r, s = run(inputs(), cfg)
    assert len(r) == 2
    assert r.weight_end_g.iloc[0] - 4900 == pytest.approx(unfasted)
    last = r.iloc[-1]
    fasted_gain = gain(last.weight_start_g, cfg, operation_fasting_days=3)
    assert last.weight_end_g - last.weight_start_g == pytest.approx(fasted_gain)
    assert s.policy_status.iloc[0] == "harvested"
    assert r.harvested_fish.gt(0).sum() == 1 and r.fish_end.iloc[-1] == 0
    assert s.harvest_mean_weight_kg.iloc[0] > 5  # retain weekly overshoot
    assert_conserved(r)
    np.testing.assert_allclose(r.feed_kg, cfg.fcr * r.fish_start * (r.weight_end_g - r.weight_start_g) / 1000)


def test_cohort_fish_and_biomass_are_conserved():
    r, s = run(inputs(), config(initial_weight_g=4500))
    assert s.policy_status.iloc[0] == "harvested"
    assert r.occupied_cages.iloc[:-1].eq(6).all() and r.occupied_cages.iloc[-1] == 0
    assert_conserved(r)
    assert abs(s.accounting_residual_fish.iloc[0]) < 1e-9
    assert s.harvest_mean_weight_kg.iloc[0] == pytest.approx(r.harvested_biomass_kg.sum() / r.harvested_fish.sum())


@pytest.mark.parametrize("changes", [{"site_mab_kg": 500.}, {"cage_volume_m3": 20., "max_density_kg_m3": 25.}])
def test_capacity_failure_precedes_whole_cohort_collection(changes):
    r, s = run(inputs(), config(initial_fish=100, initial_weight_g=4990, cages=1, **changes))
    assert r.weight_end_g.iloc[0] >= 5000
    assert s.policy_status.iloc[0] == "capacity_infeasible"
    assert r.harvested_fish.sum() == 0 and r.fish_end.iloc[-1] > 0


def test_capacity_breach_at_start_fish_and_end_weight_cannot_be_hidden_by_deaths():
    cfg = config(initial_fish=100, initial_weight_g=1000, site_mab_kg=106.5, fasting_days_thermal=0)
    r, s = run(inputs(4, thermal_week=0), cfg)
    assert len(r) == 1 and r.biomass_end_kg.iloc[0] <= cfg.site_mab_kg < r.peak_biomass_kg.iloc[0]
    assert not r.mab_ok.iloc[0]
    assert s.policy_status.iloc[0] == "capacity_infeasible"


def test_no_upper_weight_limit():
    r, s = run(inputs(), config(initial_weight_g=5500))
    assert s.policy_status.iloc[0] == "harvested"
    assert len(r) == 1 and r.fish_end.iloc[0] == 0
    assert s.harvest_mean_weight_kg.iloc[0] > 5.5


def test_treatment_fasting_overlaps_and_short_horizon_stays_incomplete():
    cfg = config(initial_weight_g=4900)
    x = inputs(1, thermal_week=0)
    r, s = run(x, cfg)
    assert s.policy_status.iloc[0] == "target_not_reached_within_input"
    assert pd.isna(s.harvest_date.iloc[0]) and s.remaining_fish.iloc[0] > 0
    treatment = dict(coverage=1, fasting_days=cfg.fasting_days_thermal)
    assert r.weight_end_g.iloc[0] - 4900 == pytest.approx(gain(4900, cfg, **treatment))
    cfg = replace(cfg, initial_weight_g=4990)
    r, s = run(x, cfg)
    assert s.policy_status.iloc[0] == "harvested"
    # Harvest fasting (3 days) lies within the 5 treatment fasting days of the whole site.
    assert r.weight_end_g.iloc[0] - 4990 == pytest.approx(gain(4990, cfg, **treatment))
    expected = (600 - r.baseline_deaths.iloc[0]) * r.treatment_mortality_rate.iloc[0]
    assert r.treatment_deaths.iloc[0] == pytest.approx(expected)


def test_harvest_at_default_degree_day_fasting():
    # At 10 C the default harvest fasting is 50 / 10 = 5 days for every fish.
    cfg = config(harvest_fasting_degree_days=ModelConfig().harvest_fasting_degree_days)
    r, s = run(inputs(), cfg)
    assert s.policy_status.iloc[0] == "harvested"
    last = r.iloc[-1]
    assert last.weight_end_g - last.weight_start_g == pytest.approx(gain(last.weight_start_g, cfg, operation_fasting_days=5))
    assert last.weight_end_g >= cfg.harvest_weight_g
    earlier = r.iloc[:-1]
    assert (earlier.weight_start_g + [gain(w, cfg, operation_fasting_days=5) for w in earlier.weight_start_g]
            < cfg.harvest_weight_g).all()
    assert_conserved(r)


def test_harvest_fasting_is_fifty_degree_days_capped_at_a_week():
    cfg = ModelConfig()
    assert harvest_fasting(cfg, 10) == pytest.approx(5)
    assert harvest_fasting(cfg, 14) == pytest.approx(50 / 14)
    assert harvest_fasting(cfg, 5) == cfg.harvest_fasting_max_days == 7
    assert harvest_fasting(replace(cfg, harvest_fasting_degree_days=None), 10) == cfg.harvest_fasting_days


def split_config(**changes):
    # Stocked in 2 of 4 cages; the start weight reaches 3 kg in week 2.
    return config(**{**dict(initial_fish=400, initial_weight_g=2800, cages=4, stocked_cages=2), **changes})


def split_week_index(r, cfg):
    return int(r.weight_start_g.ge(cfg.split_weight_g).idxmax())


def test_split_into_all_cages_at_split_weight():
    cfg = split_config()
    r, s = run(inputs(), cfg)
    t = split_week_index(r, cfg)
    assert r.index[r.split].tolist() == [t]
    assert r.occupied_cages.iloc[:t].eq(2).all() and r.occupied_cages.iloc[t:].eq(4).all()
    assert r.moved_fish.iloc[t] == pytest.approx(r.fish_end.iloc[t] / 2) and r.moved_fish.sum() == r.moved_fish.iloc[t]
    assert r.moved_biomass_kg.iloc[t] == pytest.approx(r.biomass_end_kg.iloc[t] / 2)
    # Split fasting for all fish.
    assert r.operation_fasting_days.iloc[t] == cfg.split_fasting_days
    split = r.iloc[t]
    expected = gain(split.weight_start_g, cfg, operation_fasting_days=cfg.split_fasting_days)
    assert split.weight_end_g - split.weight_start_g == pytest.approx(expected)
    assert s.split_date.iloc[0] == split.state_date and not s.split_with_treatment.iloc[0]
    assert_conserved(r)


@pytest.mark.parametrize("offset,moved", [(2, True), (3, False)])
def test_split_moves_to_crowding_treatment_within_window(offset, moved):
    cfg = split_config()
    t = split_week_index(run(inputs(), cfg)[0], cfg)
    r, s = run(inputs(thermal_week=t + offset), cfg)
    assert r.index[r.split].tolist() == [t + offset if moved else t]
    assert s.split_with_treatment.iloc[0] == moved


def test_no_split_when_stocked_in_every_cage():
    r, s = run(inputs(), split_config(stocked_cages=4))
    assert not r.split.any() and r.moved_fish.sum() == 0 and r.occupied_cages.eq(4).all()
    assert pd.isna(s.split_date.iloc[0])
