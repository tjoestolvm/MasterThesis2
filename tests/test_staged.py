from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.growth import weekly_growth_g
from production_strategies.base import StrategyConfig
from production_strategies.staged import StagedStrategyConfig, prepare, run


def config(**kwargs):
    values=dict(initial_fish=100,initial_weight_g=900,cages=6,harvest_policy='cage_by_cage',harvest_weight_g=5500)
    values.update(kwargs)
    return replace(ModelConfig(),**values)


def strategy(**kwargs):
    nursery=StrategyConfig('semi_closed','semi_closed','preventlice',2,2,
        assume_reported_delousing_indication=True,cage_volume_m3=60000,max_density_kg_m3=45,baseline_cycle_mortality=.02)
    growout=kwargs.pop('growout',StrategyConfig('conventional_matched','conventional','preventlice',1,1))
    return StagedStrategyConfig('staged_test',nursery,growout,**kwargs)


def data(n=70):
    return pd.DataFrame(dict(date=pd.date_range('2024-01-01',periods=n,freq='7D'),
        temperature_celsius=10,intervention_count=0))


def test_complete_staged_run_conserves_fish_and_biomass_at_both_levels():
    r,s=run((data(),data()),strategy(),config())
    assert s.policy_status.iloc[0]=='harvested'
    assert s.harvest_operation_count.iloc[0]==6
    assert r.transfer_occurred.sum()==1
    assert s.transfer_weight_kg.iloc[0]>=1
    assert r.loc[r.stage.eq('nursery'),'harvested_fish'].sum()==0
    assert r.transfer_fasting_days.sum()==3
    assert list(r.week_index)==list(range(len(r)))
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.baseline_deaths+r.treatment_deaths+r.harvested_fish)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-8)
    assert abs(s.accounting_residual_fish.iloc[0])<1e-8
    c=pd.DataFrame(r.attrs['cage_results'])
    np.testing.assert_allclose(c.fish_start+c.transfer_in_fish,
        c.fish_end+c.baseline_deaths+c.treatment_deaths+c.harvested_fish+c.transfer_out_fish,atol=1e-8)
    np.testing.assert_allclose(c.fish_start*c.weight_start_g/1000+c.biomass_growth_kg+c.transfer_in_biomass_kg,
        c.biomass_end_kg+c.mortality_biomass_kg+c.harvested_biomass_kg+c.transfer_out_biomass_kg,atol=1e-8)
    assert c.transfer_in_fish.sum()==pytest.approx(c.transfer_out_fish.sum())
    incoming=c.loc[c.row_kind.eq('transfer_in')]
    assert len(incoming)==6 and incoming.fish_end.nunique()==1
    event=r.attrs['transfer_events'][0]
    assert event['fish_before']==pytest.approx(event['fish_after'])
    assert event['transfer_deaths']==0


@pytest.mark.parametrize("transfer_weight_g",[700,1500,2000])
def test_staged_strategy_transfers_at_configured_weight(transfer_weight_g):
    st=strategy(transfer_weight_g=transfer_weight_g)
    result,summary=run((data(),data()),st,config(initial_weight_g=150))
    assert summary.transfer_status.iloc[0]=='transferred'
    assert summary.transfer_weight_kg.iloc[0]*1000>=transfer_weight_g


def test_open_stage_mortality_uses_continuing_age_and_shared_profile():
    cfg=config();r,s=run((data(),data()),strategy(),cfg)
    open_first=r.loc[r.stage.eq('growout')].iloc[0]
    assert open_first.week_index>0
    assert open_first.baseline_mortality_rate==pytest.approx(baseline_weekly_mortality(int(open_first.week_index),cfg))
    assert open_first.baseline_mortality_rate!=pytest.approx(baseline_weekly_mortality(0,cfg))
    nursery_last=r.loc[r.stage.eq('nursery')].iloc[-1]
    assert open_first.fish_start==pytest.approx(nursery_last.fish_end)
    assert open_first.weight_start_g==pytest.approx(nursery_last.weight_end_g)
    assert s.cumulative_feed_kg.iloc[0]==pytest.approx(r.feed_kg.sum())


def test_submerged_growout_uses_submerged_profile_and_preserves_accounts():
    active=data()
    active['intervention_count']=1
    active['intervention_methods']='termisk'
    active['intervention_notes']='hele lokaliteten'
    growout=StrategyConfig(
        'submerged','submerged','preventlice',15,30,retained_episode_parity=0,
        minimum_site_depth_m=60,air_access_assumed=True,
    )
    staged_strategy=strategy(growout=growout)
    dates=pd.date_range(active.date.iloc[0],periods=500)
    depths=[2,*range(15,31)]
    profile=pd.DataFrame(
        [(date,depth,10. if depth==2 else 14.) for date in dates for depth in depths],
        columns=['date','depth','meanTemp'],
    )
    prepared,audit=prepare(active,profile,staged_strategy,config())
    result,summary=run(prepared,staged_strategy,config())
    nursery=result.loc[result.stage.eq('nursery')]
    growout_result=result.loc[result.stage.eq('growout')]
    assert (nursery.temperature_c==10).all()
    assert (growout_result.temperature_c==14).all()
    assert growout_result.stage_technology.eq('submerged').all()
    assert staged_strategy.minimum_site_depth_m==60
    assert set(audit.stage)=={'nursery','growout'}
    assert audit.groupby('stage').size().to_dict()=={'growout':70,'nursery':70}
    assert summary.transfer_status.iloc[0]=='transferred'
    np.testing.assert_allclose(
        result.fish_start,
        result.fish_end+result.baseline_deaths+result.treatment_deaths+result.harvested_fish,
    )
    np.testing.assert_allclose(result.biomass_accounting_residual_kg,0,atol=1e-8)


def test_treatment_schedule_switches_on_calendar_date_and_temperature_switches():
    active=data(30)
    active['intervention_count']=1;active['intervention_methods']='termisk';active['intervention_notes']='hele lokaliteten'
    profile=pd.DataFrame([(d,z,8. if z==1 else 12.) for d in pd.date_range(active.date.iloc[0],periods=210) for z in [1,2]],columns=['date','depth','meanTemp'])
    prepared,audit=prepare(active,profile,strategy(),config())
    r,s=run(prepared,strategy(),config())
    a=r.loc[r.stage.eq('nursery')];b=r.loc[r.stage.eq('growout')]
    assert (a.temperature_c==12).all() and (b.temperature_c==8).all()
    assert a.treatment_deaths.sum()==0 and b.treatment_deaths.sum()>0
    assert b.date.iloc[0]==a.state_date.iloc[-1]
    assert b.post_effect_from_previous_week_coverage.iloc[0]==0
    assert b.post_effect_from_previous_week_coverage.iloc[1]==1
    assert not audit.retained.any()  # runner reclassifies open-stage audit rows
    with pytest.raises(ValueError,match='Incomplete'):
        prepare(active,profile.iloc[1:],strategy(),config())


def test_retained_treatment_penalty_crosses_transfer_and_fasting_overlaps():
    a=data();a['intervention_count']=1;a['intervention_methods']='ferskvann';a['intervention_notes']='hele lokaliteten'
    r,_=run((a,data()),strategy(),config())
    last=r.loc[r.stage.eq('nursery')].iloc[-1]
    first=r.loc[r.stage.eq('growout')].iloc[0]
    assert first.post_effect_from_previous_week_coverage==1
    assert first.post_effect_from_previous_week_delta_tgc==config().delta_tgc_freshwater
    _,gain=weekly_growth_g(last.weight_start_g,last.temperature_c,config(),
        last.post_effect_from_previous_week_coverage,last.post_effect_from_previous_week_delta_tgc,1,4)
    assert last.actual_gain_g==pytest.approx(gain)  # 3 extra days overlap four treatment days


def test_short_input_does_not_force_transfer():
    r,s=run((data(1),data(1)),strategy(),config(initial_weight_g=150))
    assert s.transfer_status.iloc[0]=='not_reached'
    assert len(r.attrs['transfer_events'])==0
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert r.occupied_cages.iloc[-1]==1
    assert r.transfer_fasting_days.sum()==0


def test_transfer_at_input_end_records_receiving_stock_without_inventing_growth():
    r,_=run((data(),data()),strategy(),config())
    n=int(r.stage.eq('nursery').sum())
    short,s=run((data(n),data(n)),strategy(),config())
    assert s.transfer_status.iloc[0]=='transferred' and s.growout_weeks.iloc[0]==0
    assert s.occupied_cages.iloc[0]==6 and s.remaining_fish.iloc[0]>0
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'


def test_receiving_capacity_failure_retains_nursery_stock_without_sale():
    r,s=run((data(),data()),strategy(),config(max_fish_per_cage=1))
    assert s.policy_status.iloc[0]=='receiving_capacity_infeasible'
    assert s.transfer_status.iloc[0]=='receiving_capacity_infeasible'
    assert r.harvested_fish.sum()==0 and s.occupied_cages.iloc[0]==1
    assert r.attrs['transfer_events'][0]['receiving_fish_count_ok']==False
    assert not r.transfer_occurred.any()


def test_nursery_capacity_failure_stops_without_transfer():
    st=strategy();st=replace(st,nursery=replace(st.nursery,cage_volume_m3=2))
    r,s=run((data(),data()),st,config())
    assert s.policy_status.iloc[0]=='capacity_infeasible'
    assert s.transfer_status.iloc[0]=='not_reached'
    assert not r.pre_mortality_density_ok.iloc[0]


@pytest.mark.parametrize('changes',[{'transfer_fasting_days':8},{'transfer_weight_g':float('nan')},
                                   {'nursery_max_fish_per_cage':0},{'nursery_cages':2}])
def test_invalid_stage_settings_rejected(changes):
    with pytest.raises(ValueError):strategy(**changes)
