"""Whole-cohort target, fasting, capacity precedence and conservation."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.harvest import run_operational
from aquaculture_model.growth import weekly_growth_g


def inputs(n=12):
    return pd.DataFrame(dict(date=pd.date_range('2024-01-01', periods=n, freq='7D'),
                             temperature_celsius=10., intervention_count=0))


def config(**changes):
    values=dict(harvest_policy='whole_cohort',initial_fish=600,initial_weight_g=4900,cages=6)
    values.update(changes)
    values.setdefault('harvest_fasting_degree_days', None)  # fixed-day regression tests
    return replace(ModelConfig(),**values)


def test_fasting_candidate_defers_collection_without_repeated_fasting():
    cfg=config()
    unfasted=weekly_growth_g(4900,10,cfg)[1]
    fasted=weekly_growth_g(4900,10,cfg,additional_fasting_days=3)[1]
    assert 4900+fasted < 5000 <= 4900+unfasted
    r,s=run_operational(inputs(),cfg)
    assert r.harvest_fasting_cage_count.tolist()==[0,6]
    assert r.actual_gain_g.iloc[0]==pytest.approx(unfasted)
    assert r.actual_gain_g.iloc[-1]==pytest.approx(weekly_growth_g(r.weight_start_g.iloc[-1],10,cfg,additional_fasting_days=3)[1])
    assert s.policy_status.iloc[0]=='harvested' and s.harvest_operation_count.iloc[0]==1
    assert r.harvested_fish.gt(0).sum()==1 and r.fish_end.iloc[-1]==0
    assert s.harvest_mean_weight_kg.iloc[0]>5  # retain weekly overshoot
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.harvested_fish+r.baseline_deaths+r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-9)
    np.testing.assert_allclose(r.feed_kg,cfg.fcr*r.fish_start*r.actual_gain_g/1000)


@pytest.mark.parametrize('changes',[{'site_mab_kg':500.}, {'cage_volume_m3':20.,'max_density_kg_m3':25.}])
def test_capacity_failure_precedes_whole_cohort_collection(changes):
    cfg=config(initial_fish=100,initial_weight_g=4990,cages=1,**changes)
    r,s=run_operational(inputs(),cfg)
    assert r.weight_end_g.iloc[0]>=5000
    assert s.policy_status.iloc[0]=='capacity_infeasible'
    assert r.harvested_fish.sum()==0 and r.fish_end.iloc[-1]>0


def test_no_upper_window_or_collection_slot_restriction():
    cfg=config(initial_weight_g=5500,harvest_cages_per_week=0,harvest_max_batch_biomass_kg=1)
    r,s=run_operational(inputs(),cfg)
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvest_cage_count.iloc[0]==6
    assert s.harvest_mean_weight_kg.iloc[0]>5.5


def test_treatment_fasting_overlaps_and_short_horizon_stays_incomplete():
    cfg=config(initial_weight_g=4900)
    x=inputs(1)
    x['intervention_count']=1
    x['intervention_methods']='termisk'
    x['intervention_notes']='hele lokaliteten'
    r,s=run_operational(x,cfg)
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert r.harvest_fasting_cage_count.sum()==0
    cfg=replace(cfg,initial_weight_g=4990)
    r,s=run_operational(x,cfg)
    control=run_simulation(x,cfg,stop_at_harvest=False,stop_at_constraint=False)
    assert s.policy_status.iloc[0]=='harvested'
    assert r.actual_gain_g.iloc[0]==pytest.approx(control.actual_gain_g.iloc[0])
    assert r.treatment_deaths.iloc[0]==pytest.approx(control.treatment_deaths.iloc[0])


@pytest.mark.parametrize('changes',[{'harvest_weight_g':float('nan')},{'harvest_fasting_days':8}])
def test_invalid_whole_cohort_settings(changes):
    with pytest.raises(ValueError):
        run_operational(inputs(),config(**changes))


def test_harvest_fasting_is_fifty_degree_days_capped_at_a_week():
    from aquaculture_model.cage_harvest import harvest_fasting
    cfg = ModelConfig()
    assert harvest_fasting(cfg, 10) == pytest.approx(5)
    assert harvest_fasting(cfg, 14) == pytest.approx(50 / 14)
    assert harvest_fasting(cfg, 5) == 7
    assert harvest_fasting(replace(cfg, harvest_fasting_degree_days=None), 10) == cfg.harvest_fasting_days
