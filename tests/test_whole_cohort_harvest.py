"""Whole-cohort target, fasting, capacity precedence and conservation."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.cage_harvest import run_cage_harvest
from aquaculture_model.growth import weekly_growth_g


def inputs(n=12):
    return pd.DataFrame(dict(date=pd.date_range('2024-01-01', periods=n, freq='7D'),
                             temperature_celsius=10., intervention_count=0))


def config(**changes):
    values=dict(initial_fish=600,initial_weight_g=4900,cages=6)
    values.update(changes)
    values.setdefault('stocked_cages', values['cages'])  # no split unless a test asks for one
    values.setdefault('harvest_fasting_degree_days', None)  # fixed-day regression tests
    return replace(ModelConfig(),**values)


def test_fasting_candidate_defers_collection_without_repeated_fasting():
    cfg=config()
    unfasted=weekly_growth_g(4900,10,cfg)[1]
    fasted=weekly_growth_g(4900,10,cfg,additional_fasting_days=3)[1]
    assert 4900+fasted < 5000 <= 4900+unfasted
    r,s=run_cage_harvest(inputs(),cfg)
    assert len(r)==2
    assert r.actual_gain_g.iloc[0]==pytest.approx(unfasted)
    assert r.actual_gain_g.iloc[-1]==pytest.approx(weekly_growth_g(r.weight_start_g.iloc[-1],10,cfg,additional_fasting_days=3)[1])
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvested_fish.gt(0).sum()==1 and r.fish_end.iloc[-1]==0
    assert s.harvest_mean_weight_kg.iloc[0]>5  # retain weekly overshoot
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.harvested_fish+r.baseline_deaths+r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-9)
    np.testing.assert_allclose(r.feed_kg,cfg.fcr*r.fish_start*r.actual_gain_g/1000)


def test_cohort_fish_and_biomass_are_conserved():
    cfg=config(initial_weight_g=4500)
    r,s=run_cage_harvest(inputs(),cfg)
    assert s.policy_status.iloc[0]=='harvested'
    assert r.occupied_cages.iloc[:-1].eq(6).all() and r.occupied_cages.iloc[-1]==0
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.harvested_fish+r.baseline_deaths+r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_start_kg+r.biomass_growth_kg,
        r.biomass_end_kg+r.mortality_biomass_kg+r.harvested_biomass_kg,atol=1e-9)
    assert abs(s.accounting_residual_fish.iloc[0])<1e-9
    assert s.harvest_mean_weight_kg.iloc[0]==pytest.approx(r.harvested_biomass_kg.sum()/r.harvested_fish.sum())


def test_no_harvest_matches_unchanged_biology():
    cfg=config(initial_weight_g=150)
    a,_=run_cage_harvest(inputs(4),cfg)
    b=run_simulation(inputs(4),cfg,stop_at_harvest=False,stop_at_constraint=False)
    for col in ['weight_end_g','fish_end','feed_kg','baseline_deaths','treatment_deaths']:
        np.testing.assert_allclose(a[col],b[col],rtol=1e-13)
    assert a.harvested_fish.sum()==0


@pytest.mark.parametrize('changes',[{'site_mab_kg':500.}, {'cage_volume_m3':20.,'max_density_kg_m3':25.}])
def test_capacity_failure_precedes_whole_cohort_collection(changes):
    cfg=config(initial_fish=100,initial_weight_g=4990,cages=1,**changes)
    r,s=run_cage_harvest(inputs(),cfg)
    assert r.weight_end_g.iloc[0]>=5000
    assert s.policy_status.iloc[0]=='capacity_infeasible'
    assert r.harvested_fish.sum()==0 and r.fish_end.iloc[-1]>0


def test_pre_mortality_peak_cannot_be_hidden_by_deaths():
    cfg=config(initial_fish=100,initial_weight_g=1000,site_mab_kg=106.5,fasting_days_thermal=0)
    x=inputs(4)
    x.loc[0,'intervention_count']=1
    x.loc[0,'intervention_methods']='termisk'
    x.loc[0,'intervention_notes']='hele lokaliteten'
    r,s=run_cage_harvest(x,cfg)
    assert len(r)==1 and r.biomass_before_harvest_kg.iloc[0]<=cfg.site_mab_kg
    assert not r.pre_mortality_mab_ok.iloc[0]
    assert s.policy_status.iloc[0]=='capacity_infeasible'


def test_no_upper_weight_limit():
    cfg=config(initial_weight_g=5500)
    r,s=run_cage_harvest(inputs(),cfg)
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvested_fish.iloc[0]==r.fish_before_harvest.iloc[0]
    assert s.harvest_mean_weight_kg.iloc[0]>5.5


def test_treatment_fasting_overlaps_and_short_horizon_stays_incomplete():
    cfg=config(initial_weight_g=4900)
    x=inputs(1)
    x['intervention_count']=1
    x['intervention_methods']='termisk'
    x['intervention_notes']='hele lokaliteten'
    r,s=run_cage_harvest(x,cfg)
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert pd.isna(s.harvest_date.iloc[0]) and s.remaining_fish.iloc[0]>0
    # Not harvested: no harvest fasting on top of the treatment fasting.
    control=run_simulation(x,cfg,stop_at_harvest=False,stop_at_constraint=False)
    assert r.actual_gain_g.iloc[0]==pytest.approx(control.actual_gain_g.iloc[0])
    cfg=replace(cfg,initial_weight_g=4990)
    r,s=run_cage_harvest(x,cfg)
    control=run_simulation(x,cfg,stop_at_harvest=False,stop_at_constraint=False)
    assert s.policy_status.iloc[0]=='harvested'
    assert r.actual_gain_g.iloc[0]==pytest.approx(control.actual_gain_g.iloc[0])
    assert r.treatment_deaths.iloc[0]==pytest.approx(control.treatment_deaths.iloc[0])


@pytest.mark.parametrize('changes',[{'harvest_weight_g':float('nan')},{'harvest_fasting_days':8},
                                    {'harvest_fasting_days':float('nan')},{'harvest_fasting_degree_days':-1}])
def test_invalid_whole_cohort_settings(changes):
    with pytest.raises(ValueError):
        run_cage_harvest(inputs(),config(**changes))


def test_harvest_fasting_is_fifty_degree_days_capped_at_a_week():
    from aquaculture_model.cage_harvest import harvest_fasting
    cfg = ModelConfig()
    assert harvest_fasting(cfg, 10) == pytest.approx(5)
    assert harvest_fasting(cfg, 14) == pytest.approx(50 / 14)
    assert harvest_fasting(cfg, 5) == 7
    assert harvest_fasting(replace(cfg, harvest_fasting_degree_days=None), 10) == cfg.harvest_fasting_days


def split_config(**changes):
    # Stocked in 2 of 4 cages; the start weight reaches 3 kg in week 2.
    return config(**{**dict(initial_fish=400,initial_weight_g=2800,cages=4,stocked_cages=2),**changes})


def test_split_into_all_cages_at_split_weight():
    cfg=split_config()
    r,s=run_cage_harvest(inputs(),cfg)
    t=int(r.weight_start_g.ge(cfg.split_weight_g).idxmax())
    assert r.index[r.split].tolist()==[t]
    assert r.occupied_cages.iloc[:t].eq(2).all() and r.occupied_cages.iloc[t:].eq(4).all()
    assert r.moved_fish.iloc[t]==pytest.approx(r.fish_end.iloc[t]/2) and r.moved_fish.sum()==r.moved_fish.iloc[t]
    assert r.moved_biomass_kg.iloc[t]==pytest.approx(r.biomass_end_kg.iloc[t]/2)
    # Split fasting for all fish.
    assert r.operation_fasting_days.iloc[t]==cfg.split_fasting_days
    assert r.actual_gain_g.iloc[t]==pytest.approx(weekly_growth_g(r.weight_start_g.iloc[t],10,cfg,
        additional_fasting_days=cfg.split_fasting_days)[1])
    assert s.split_date.iloc[0]==r.state_date.iloc[t] and not s.split_with_treatment.iloc[0]
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-9)


@pytest.mark.parametrize('offset,moved',[(2,True),(3,False)])
def test_split_moves_to_crowding_treatment_within_window(offset,moved):
    cfg=split_config()
    t=int(run_cage_harvest(inputs(),cfg)[0].weight_start_g.ge(cfg.split_weight_g).idxmax())
    x=inputs()
    x.loc[t+offset,['intervention_count','intervention_methods','intervention_notes']]=[1,'termisk','hele lokaliteten']
    r,s=run_cage_harvest(x,cfg)
    assert r.index[r.split].tolist()==[t+offset if moved else t]
    assert s.split_with_treatment.iloc[0]==moved


def test_no_split_when_stocked_in_every_cage():
    r,s=run_cage_harvest(inputs(),split_config(stocked_cages=4))
    assert not r.split.any() and r.moved_fish.sum()==0 and r.occupied_cages.eq(4).all()
    assert pd.isna(s.split_date.iloc[0])
