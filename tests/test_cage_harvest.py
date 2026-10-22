from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.harvest import run_operational


def inputs(n=24, temp=8):
    return pd.DataFrame(dict(date=pd.date_range('2024-01-01',periods=n,freq='7D'),temperature_celsius=temp,intervention_count=0))


def config(**changes):
    values = dict(initial_fish=800,initial_weight_g=4500,site_mab_kg=100000,
                  cages=8,harvest_policy='cage_by_cage',harvest_weight_g=5500)
    values.update(changes)
    return replace(ModelConfig(),**{**dict(growth_table_path="data/growth/skretting_2012_sgr.csv", fcr_source="constant"),**values})  # legacy 2012-table regression


def test_cages_empty_one_at_a_time_and_conserve_fish_biomass():
    cfg = config()
    r,s = run_operational(inputs(),cfg)
    c = pd.DataFrame(r.attrs['cage_results'])
    h = c.loc[c.harvested_fish.gt(0)]
    assert s.policy_status.iloc[0]=='harvested'
    assert len(h)==8 and h.cage_id.nunique()==8
    assert h.groupby('state_date').size().max()==1
    assert h.weight_end_g.between(4500,5500).all()
    assert r.occupied_cages.iloc[-1]==0
    assert r.pre_mortality_mab_ok.all() and r.pre_mortality_density_ok.all()
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.harvested_fish+r.baseline_deaths+r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-9)
    np.testing.assert_allclose(c.fish_start,c.fish_end+c.harvested_fish+c.baseline_deaths+c.treatment_deaths)
    np.testing.assert_allclose(c.fish_start*c.weight_start_g/1000+c.biomass_growth_kg,
        c.biomass_end_kg+c.mortality_biomass_kg+c.harvested_biomass_kg,atol=1e-9)
    assert abs(s.accounting_residual_fish.iloc[0])<1e-9
    assert s.harvest_mean_weight_kg.iloc[0]==pytest.approx(h.harvested_biomass_kg.sum()/h.harvested_fish.sum())
    empty = c.fish_start.eq(0)
    assert (c.loc[empty,['feed_kg','baseline_deaths','treatment_deaths','harvested_fish']]==0).all().all()


def test_only_scheduled_cage_fasts_and_remaining_density_is_not_diluted():
    cfg = config()
    r,s = run_operational(inputs(),cfg)
    c = pd.DataFrame(r.attrs['cage_results'])
    event = c.loc[c.harvested_fish.gt(0)].iloc[0]
    same = c.loc[c.date.eq(event.date)]
    other = same.loc[same.cage_id.ne(event.cage_id)].iloc[0]
    assert event.harvest_fasting_days==3 and other.harvest_fasting_days==0
    assert event.weight_end_g-event.weight_start_g==pytest.approx((other.weight_end_g-other.weight_start_g)*4/7)
    assert event.feed_kg==pytest.approx(other.feed_kg*4/7)
    row = r.loc[r.date.eq(event.date)].iloc[0]
    assert row.occupied_cages==7
    assert row.density_kg_m3==pytest.approx(other.density_end_kg_m3)
    assert row.fish_per_cage==pytest.approx(other.fish_end)


def test_harvest_and_treatment_fasting_overlap_without_double_counting():
    x = inputs(2)
    x['intervention_count']=1
    x['intervention_methods']='termisk'
    x['intervention_notes']='hele lokaliteten'
    cfg = config(cages=1,initial_fish=100,initial_weight_g=5450)
    r,_ = run_operational(x,cfg)
    control = run_simulation(x,cfg,stop_at_harvest=False,stop_at_constraint=False)
    assert r.harvest_cage_count.iloc[0]==1
    assert r.feed_kg.iloc[0]==pytest.approx(control.feed_kg.iloc[0])
    assert r.treatment_deaths.iloc[0]==pytest.approx(control.treatment_deaths.iloc[0])


def test_no_harvest_matches_unchanged_biology():
    cfg = config(initial_weight_g=150)
    a,_ = run_operational(inputs(4),cfg)
    b = run_simulation(inputs(4),cfg,stop_at_harvest=False,stop_at_constraint=False)
    for col in ['weight_end_g','fish_end','feed_kg','baseline_deaths','treatment_deaths']:
        np.testing.assert_allclose(a[col],b[col],rtol=1e-13)
    assert a.harvested_fish.sum()==0


def test_capacity_failure_is_not_hidden_by_final_clearance_or_mortality():
    cfg=config(initial_weight_g=4000,site_mab_kg=3201)
    r,s=run_operational(inputs(),cfg)
    assert len(r)==1 and s.policy_status.iloc[0]=='capacity_infeasible'
    assert r.harvested_fish.sum()==0 and r.fish_end.iloc[-1]>0


def test_density_failure_cannot_be_solved_by_empty_volume():
    cfg=config(initial_weight_g=4000,max_density_kg_m3=400.1/60806)
    r,s=run_operational(inputs(),cfg)
    assert s.policy_status.iloc[0]=='capacity_infeasible'
    assert not r.pre_mortality_density_ok.iloc[0]
    assert r.mab_ok.all()


def test_late_start_flags_window_failure_without_unlimited_clearance():
    r,s=run_operational(inputs(),config(initial_weight_g=5490))
    assert s.policy_status.iloc[0]=='harvest_window_infeasible'
    assert r.harvest_cage_count.max()<=1
    assert s.remaining_fish.iloc[0]>0


def test_optional_transport_cap_is_enforced():
    r,s=run_operational(inputs(),config(harvest_max_batch_biomass_kg=1))
    assert s.policy_status.iloc[0]=='transport_infeasible'
    assert r.harvested_fish.sum()==0


def test_short_horizon_retains_fish_without_inventing_future_inputs():
    r,s=run_operational(inputs(1),config())
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert s.remaining_fish.iloc[0]>0 and pd.isna(s.harvest_date.iloc[0])
    assert len(r)==1


def test_two_collection_slots_are_explicit_and_respected():
    r,s=run_operational(inputs(),config(harvest_cages_per_week=2))
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvest_cage_count.max()==2
    assert s.harvest_operation_count.iloc[0]==8


@pytest.mark.parametrize('changes',[
    {'harvest_cages_per_week':0},{'harvest_cages_per_week':1.5},
    {'harvest_fasting_days':8},{'harvest_fasting_days':float('nan')},
    {'harvest_max_batch_biomass_kg':-1},{'minimum_partial_harvest_weight_g':6000}])
def test_invalid_schedule_rejected(changes):
    with pytest.raises(ValueError):
        run_operational(inputs(),config(**changes))


def test_exact_upper_threshold_with_zero_growth_still_triggers_collection():
    r,s=run_operational(inputs(1,temp=0),config(cages=1,initial_fish=100,initial_weight_g=5500,harvest_fasting_days=7))
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvest_cage_count.iloc[0]==1


def test_anticipatory_collections_keep_mab_below_limit():
    cfg=config(site_mab_kg=3900)
    r,s=run_operational(inputs(),cfg)
    assert s.policy_status.iloc[0]=='harvested'
    assert (r.peak_biomass_kg <= cfg.site_mab_kg+1e-9).all()
    control=run_simulation(inputs(),cfg,stop_at_harvest=False,stop_at_constraint=False)
    assert not control.pre_mortality_mab_ok.all()
    assert r.harvest_date.min() < control.loc[~control.pre_mortality_mab_ok,'state_date'].min()
