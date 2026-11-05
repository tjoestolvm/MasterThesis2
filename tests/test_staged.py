from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.growth import potential_gain, growth_retention
from production_strategies.base import StrategyConfig
from production_strategies.staged import StagedStrategyConfig, prepare, run


def config(**changes):
    return replace(ModelConfig(), **{**dict(initial_fish=100, initial_weight_g=900), **changes})


NURSERY = StrategyConfig("semi_closed", "semi_closed", 2, 2, cages=1, stocked_cages=1, max_fish_per_cage=400_000,
                         cage_volume_m3=60000, max_density_kg_m3=45, baseline_cycle_mortality=.02)
OPEN = StrategyConfig("conventional", "conventional", 1, 1)
SUBMERGED = StrategyConfig("submerged", "submerged", 2, 2, lice_exposure_power=2,
                           lice_reference_depth_min_m=1, lice_reference_depth_max_m=1)


def strategy(**changes):
    return StagedStrategyConfig("staged_test", **{**dict(nursery=NURSERY, growout=OPEN), **changes})


def data(n=70):
    return pd.DataFrame(dict(date=pd.date_range("2024-01-01", periods=n, freq="7D"),
                             temperature_celsius=10, intervention_count=0))


def treated(n=30, every=1):
    active = data(n).assign(beyond_observed_fallow=False, intervention_methods="", intervention_notes="")
    weeks = active.index % every == 0
    active.loc[weeks, ["intervention_count", "intervention_methods", "intervention_notes"]] = [
        1, "termisk", "hele lokaliteten"]
    return active


def test_complete_staged_run_conserves_fish_and_biomass():
    r, s = run((data(), data()), strategy(), config())
    nursery = r.loc[r.stage.eq("nursery")]
    growout = r.loc[r.stage.eq("growout")]
    assert s.policy_status.iloc[0] == "harvested"
    assert r.harvested_fish.gt(0).sum() == 1 and nursery.harvested_fish.sum() == 0
    # Transfer: the whole cohort is moved in the last nursery week, with transfer fasting.
    moved = nursery.moved_fish.iloc[-1]
    assert r.index[r.moved_fish.gt(0)].tolist() == [nursery.index[-1]]
    assert moved == pytest.approx(nursery.fish_end.iloc[-1])
    assert nursery.occupied_cages.iloc[-1] == 1
    assert nursery.moved_biomass_kg.iloc[-1] == pytest.approx(moved * s.transfer_weight_kg.iloc[0])
    assert r.operation_fasting_days.tolist() == [0] * (len(nursery) - 1) + [3] + [0] * len(growout)
    assert s.transfer_weight_kg.iloc[0] >= 1
    # The fish go straight into every grow-out cage; no split.
    assert growout.occupied_cages.iloc[:-1].eq(ModelConfig().cages).all() and not r.split.any()
    assert growout.fish_start.iloc[0] == pytest.approx(moved)
    assert growout.weight_start_g.iloc[0] == pytest.approx(nursery.weight_end_g.iloc[-1])
    np.testing.assert_allclose(r.fish_start, r.fish_end + r.baseline_deaths + r.treatment_deaths + r.harvested_fish)
    np.testing.assert_allclose(r.biomass_start_kg + r.biomass_growth_kg,
                               r.biomass_end_kg + r.mortality_biomass_kg + r.harvested_biomass_kg, atol=1e-8)
    assert abs(s.accounting_residual_fish.iloc[0]) < 1e-8
    assert s.cumulative_feed_kg.iloc[0] == pytest.approx(r.feed_kg.sum())


def test_open_stage_uses_open_mortality():
    cfg = config()
    r, _ = run((data(), data()), strategy(), cfg)
    nursery = r.loc[r.stage.eq("nursery")]
    growout = r.loc[r.stage.eq("growout")]
    assert growout.baseline_mortality_rate.eq(baseline_weekly_mortality(cfg)).all()
    assert nursery.baseline_mortality_rate.eq(baseline_weekly_mortality(NURSERY.model_config(cfg))).all()
    assert nursery.baseline_mortality_rate.iloc[0] < growout.baseline_mortality_rate.iloc[0]


def test_treatment_schedule_switches_on_calendar_date_and_temperature_switches():
    active = treated()
    days = pd.date_range(active.date.iloc[0], periods=210)
    profile = pd.DataFrame([(d, z, 8. if z == 1 else 12.) for d in days for z in [1, 2]],
                           columns=["date", "depth", "meanTemp"])
    (nursery_data, growout_data), exposure = prepare(active, profile, strategy(), config())
    # Only the nursery removes treatments.
    assert nursery_data.intervention_count.eq(0).all() and exposure == {}
    assert growout_data.intervention_count.tolist() == active.intervention_count.tolist()
    # No lice-free period here: this test checks the schedule and temperature switch at the transfer
    r, _ = run((nursery_data, growout_data), strategy(), config(transfer_lice_free_generations=0))
    a = r.loc[r.stage.eq("nursery")]
    b = r.loc[r.stage.eq("growout")]
    assert (a.temperature_c == 12).all() and (b.temperature_c == 8).all()
    assert a.treatment_deaths.sum() == 0 and b.treatment_deaths.sum() > 0
    assert b.date.iloc[0] == a.state_date.iloc[-1]
    assert b.post_coverage.iloc[0] == 0 and b.post_coverage.iloc[1] == 1
    with pytest.raises(ValueError, match="Incomplete"):
        prepare(active, profile[~profile.date.isin(days[:3])], strategy(), config())


def test_submerged_growout_removes_growout_treatments():
    active = treated(70, every=5)
    # Copepodid density 0.25 at 2 m relative to 1 m: kept share 0.25**2.
    days = pd.date_range("2024-01-01", periods=7 * 70)
    profile = pd.DataFrame([(d, z, 10., 1. if z == 1 else .25) for d in days for z in [1, 2]],
                           columns=["date", "depth", "meanTemp", "meanCopDensity"])
    st = strategy(growout=SUBMERGED)
    (nursery_data, growout_data), exposure = prepare(active, profile, st, config())
    assert exposure["retained_lice_share"] == pytest.approx(.0625)
    assert active.intervention_count.sum() == 14 and growout_data.intervention_count.sum() == 1  # round(14 x 0.0625)
    r, s = run((nursery_data, growout_data), st, config())
    assert s.policy_status.iloc[0] == "harvested"
    growout = r.loc[r.stage.eq("growout")]
    kept = growout_data.loc[growout_data.date.isin(growout.date), "intervention_count"].gt(0).sum()
    assert growout.treatment_count.gt(0).sum() == kept <= 1


def test_lice_free_period_after_transfer_removes_early_growout_treatments():
    """At 10 C one louse generation is 5 / r(10) = 36 days: the weekly treatments in the first five
    grow-out weeks are removed, the sixth is the first kept."""
    growout_data = treated(70, every=1)
    r, s = run((data(70), growout_data), strategy(), config())
    growout = r.loc[r.stage.eq("growout")].reset_index(drop=True)
    assert growout.treatment_count.iloc[:5].eq(0).all() and growout.treatment_count.iloc[5] > 0
    assert s.treatment_weeks_quarantined.iloc[0] == 5
    # Colder water: one generation at 6 C is 68 days, so at least nine weeks are lice-free
    cold = run((data(70).assign(temperature_celsius=6), growout_data.assign(temperature_celsius=6)), strategy(), config())[0]
    assert cold.loc[cold.stage.eq("growout"), "treatment_count"].reset_index(drop=True).iloc[:9].eq(0).all()
    # Zero generations: nothing is removed
    none = run((data(70), growout_data), strategy(), config(transfer_lice_free_generations=0))[0]
    assert none.loc[none.stage.eq("growout"), "treatment_count"].iloc[0] > 0


def test_transfer_fasting_overlaps_treatment_fasting():
    cfg = config()
    a = data().assign(intervention_count=1, intervention_methods="ferskvann", intervention_notes="hele lokaliteten")
    r, _ = run((a, data()), strategy(), cfg)
    last = r.loc[r.stage.eq("nursery")].iloc[-1]
    retention = growth_retention(cfg, 1, cfg.delta_tgc_freshwater, 1, cfg.fasting_days_freshwater, 3)
    assert retention == growth_retention(cfg, 1, cfg.delta_tgc_freshwater, 1, cfg.fasting_days_freshwater, 0)
    gain = potential_gain(last.weight_start_g, 10, cfg)[0] * retention
    assert last.weight_end_g - last.weight_start_g == pytest.approx(gain)


def test_short_input_does_not_force_transfer():
    r, s = run((data(1), data(1)), strategy(), config(initial_weight_g=150))
    assert pd.isna(s.transfer_date.iloc[0]) and r.moved_fish.sum() == 0
    assert s.policy_status.iloc[0] == "target_not_reached_within_input"
    assert r.occupied_cages.iloc[-1] == 1
    assert r.operation_fasting_days.sum() == 0


def test_transfer_at_input_end_keeps_the_moved_fish_without_inventing_growth():
    full, _ = run((data(), data()), strategy(), config())
    n = int(full.stage.eq("nursery").sum())
    r, s = run((data(n), data(n)), strategy(), config())
    assert r.moved_fish.iloc[-1] > 0 and s.growout_weeks.iloc[0] == 0
    assert s.policy_status.iloc[0] == "target_not_reached_within_input"
    assert r.harvested_fish.sum() == 0 and s.harvested_fish.iloc[0] == 0 and pd.isna(s.harvest_date.iloc[0])
    assert s.remaining_fish.iloc[0] == pytest.approx(r.moved_fish.iloc[-1])
    assert abs(s.accounting_residual_fish.iloc[0]) < 1e-8


def test_receiving_capacity_failure_is_not_hidden():
    with pytest.raises(ValueError, match="fish per cage"):
        run((data(), data()), strategy(), config(max_fish_per_cage=1))


def test_nursery_capacity_failure_stops_without_transfer():
    r, s = run((data(), data()), strategy(nursery=replace(NURSERY, cage_volume_m3=2)), config())
    assert s.policy_status.iloc[0] == "capacity_infeasible"
    assert pd.isna(s.transfer_date.iloc[0]) and r.moved_fish.sum() == 0
    assert len(r) == 1 and not r.density_ok.iloc[0]


@pytest.mark.parametrize("changes", [{"nursery": OPEN}, {"growout": NURSERY}])
def test_invalid_stage_settings_rejected(changes):
    with pytest.raises(ValueError):
        strategy(**changes)


def test_transfer_weight_between_stocking_and_harvest():
    with pytest.raises(ValueError, match="Transfer target"):
        run((data(), data()), strategy(transfer_weight_g=6000), config())
