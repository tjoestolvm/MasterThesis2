from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.growth import weekly_growth_g
from production_strategies.base import StrategyConfig
from production_strategies.staged import StagedStrategyConfig, prepare, run, stage_audit


def config(**kwargs):
    values=dict(initial_fish=100,initial_weight_g=900)
    values.update(kwargs)
    return replace(ModelConfig(),**values)


NURSERY=StrategyConfig('semi_closed','semi_closed',2,2,cages=1,stocked_cages=1,max_fish_per_cage=400_000,
    cage_volume_m3=60000,max_density_kg_m3=45,baseline_cycle_mortality=.02)
OPEN=StrategyConfig('conventional','conventional',1,1)
SUBMERGED=StrategyConfig('submerged','submerged',2,2,lice_exposure_power=2,
    lice_reference_depth_min_m=1,lice_reference_depth_max_m=1)


def strategy(**kwargs):
    values=dict(nursery=NURSERY,growout=OPEN)
    values.update(kwargs)
    return StagedStrategyConfig('staged_test',**values)


def data(n=70):
    return pd.DataFrame(dict(date=pd.date_range('2024-01-01',periods=n,freq='7D'),
        temperature_celsius=10,intervention_count=0))


def test_complete_staged_run_conserves_fish_and_biomass():
    r,s=run((data(),data()),strategy(),config())
    nursery=r.loc[r.stage.eq('nursery')]
    growout=r.loc[r.stage.eq('growout')]
    assert s.policy_status.iloc[0]=='harvested'
    assert r.harvested_fish.gt(0).sum()==1 and nursery.harvested_fish.sum()==0
    # Transfer: the whole cohort is moved in the last nursery week, with transfer fasting.
    assert r.index[r.moved_fish.gt(0)].tolist()==[nursery.index[-1]]
    assert nursery.moved_fish.iloc[-1]==pytest.approx(s.transfer_fish.iloc[0])
    assert nursery.moved_biomass_kg.iloc[-1]==pytest.approx(s.transfer_fish.iloc[0]*s.transfer_weight_kg.iloc[0])
    assert r.operation_fasting_days.tolist()==[0]*(len(nursery)-1)+[3]+[0]*len(growout)
    assert s.transfer_weight_kg.iloc[0]>=1
    # The fish go straight into every grow-out cage; no split.
    assert growout.occupied_cages.iloc[:-1].eq(ModelConfig().cages).all() and not r.split.any()
    assert growout.fish_start.iloc[0]==pytest.approx(nursery.moved_fish.iloc[-1])
    assert list(r.week_index)==list(range(len(r)))
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.baseline_deaths+r.treatment_deaths+r.harvested_fish+r.moved_fish)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-8)
    assert abs(s.accounting_residual_fish.iloc[0])<1e-8


def test_open_stage_continues_age_and_uses_open_mortality():
    cfg=config()
    r,s=run((data(),data()),strategy(),cfg)
    open_first=r.loc[r.stage.eq('growout')].iloc[0]
    assert open_first.week_index>0
    assert open_first.baseline_mortality_rate==pytest.approx(baseline_weekly_mortality(int(open_first.week_index),cfg))
    assert r.loc[r.stage.eq('nursery'),'baseline_mortality_rate'].iloc[0]<open_first.baseline_mortality_rate
    nursery_last=r.loc[r.stage.eq('nursery')].iloc[-1]
    assert open_first.fish_start==pytest.approx(nursery_last.moved_fish)
    assert open_first.weight_start_g==pytest.approx(nursery_last.weight_end_g)
    assert s.cumulative_feed_kg.iloc[0]==pytest.approx(r.feed_kg.sum())


def test_treatment_schedule_switches_on_calendar_date_and_temperature_switches():
    active=data(30)
    active['intervention_count']=1;active['intervention_methods']='termisk';active['intervention_notes']='hele lokaliteten'
    profile=pd.DataFrame([(d,z,8. if z==1 else 12.) for d in pd.date_range(active.date.iloc[0],periods=210) for z in [1,2]],columns=['date','depth','meanTemp'])
    prepared,audits,_=prepare(active,profile,strategy(),config())
    r,s=run(prepared,strategy(),config())
    a=r.loc[r.stage.eq('nursery')];b=r.loc[r.stage.eq('growout')]
    assert (a.temperature_c==12).all() and (b.temperature_c==8).all()
    assert a.treatment_deaths.sum()==0 and b.treatment_deaths.sum()>0
    assert b.date.iloc[0]==a.state_date.iloc[-1]
    assert b.post_effect_from_previous_week_coverage.iloc[0]==0
    assert b.post_effect_from_previous_week_coverage.iloc[1]==1
    # Only the nursery removes treatments; the audit keeps the weeks the nursery held the fish.
    audit=stage_audit(audits,r)
    assert audit.stage.eq('nursery').all() and len(audit)==len(a) and not audit.retained.any()
    with pytest.raises(ValueError,match='Incomplete'):
        prepare(active,profile[~profile.date.isin(profile.date.unique()[:3])],strategy(),config())


def test_submerged_growout_removes_growout_treatments():
    active=data().assign(beyond_observed_fallow=False)
    treated=active.index%5==0
    active.loc[treated,'intervention_count']=1
    active.loc[treated,'intervention_methods']='termisk'
    active.loc[treated,'intervention_notes']='hele lokaliteten'
    # Copepodid density 0.25 at 2 m relative to 1 m: kept share 0.25**2.
    profile=pd.DataFrame([(d,z,10.,1. if z==1 else .25) for d in pd.date_range('2024-01-01',periods=7*70) for z in [1,2]],
                         columns=['date','depth','meanTemp','meanCopDensity'])
    st=strategy(growout=SUBMERGED)
    prepared,audits,exposure=prepare(active,profile,st,config())
    assert exposure['retained_lice_share']==pytest.approx(.0625)
    r,s=run(prepared,st,config())
    assert s.policy_status.iloc[0]=='harvested'
    growout=r.loc[r.stage.eq('growout')]
    audit=stage_audit(audits,r)
    held=audit.loc[audit.stage.eq('growout')]
    assert len(held)>=10 and held.retained.sum()<=1
    assert growout.treatment_count.gt(0).sum()==held.retained.sum()


def test_retained_treatment_penalty_crosses_transfer_and_fasting_overlaps():
    a=data();a['intervention_count']=1;a['intervention_methods']='ferskvann';a['intervention_notes']='hele lokaliteten'
    r,_=run((a,data()),strategy(),config())
    last=r.loc[r.stage.eq('nursery')].iloc[-1]
    first=r.loc[r.stage.eq('growout')].iloc[0]
    assert first.post_effect_from_previous_week_coverage==1
    assert first.post_effect_from_previous_week_delta_tgc==config().delta_tgc_freshwater
    _,gain=weekly_growth_g(last.weight_start_g,last.temperature_c,config(),
        last.post_effect_from_previous_week_coverage,last.post_effect_from_previous_week_delta_tgc,1,
        config().fasting_days_freshwater)
    assert last.actual_gain_g==pytest.approx(gain)  # 3 extra days overlap the treatment fasting days


def test_short_input_does_not_force_transfer():
    r,s=run((data(1),data(1)),strategy(),config(initial_weight_g=150))
    assert pd.isna(s.transfer_date.iloc[0]) and s.transfer_fish.iloc[0]==0
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert r.occupied_cages.iloc[-1]==1 and r.moved_fish.sum()==0
    assert r.operation_fasting_days.sum()==0


def test_transfer_at_input_end_records_transfer_without_inventing_growth():
    r,_=run((data(),data()),strategy(),config())
    n=int(r.stage.eq('nursery').sum())
    short,s=run((data(n),data(n)),strategy(),config())
    assert s.transfer_fish.iloc[0]>0 and s.growout_weeks.iloc[0]==0
    assert s.policy_status.iloc[0]=='target_not_reached_within_input'
    assert short.harvested_fish.sum()==0


def test_transfer_at_input_end_keeps_the_moved_fish_in_the_summary():
    r,_=run((data(),data()),strategy(),config())
    n=int(r.stage.eq('nursery').sum())
    _,s=run((data(n),data(n)),strategy(),config())
    assert s.harvested_fish.iloc[0]==0 and pd.isna(s.harvest_date.iloc[0])
    assert s.remaining_fish.iloc[0]>0 and abs(s.accounting_residual_fish.iloc[0])<1e-8


def test_receiving_capacity_failure_is_not_hidden():
    with pytest.raises(ValueError,match='fish per cage'):
        run((data(),data()),strategy(),config(max_fish_per_cage=1))


def test_nursery_capacity_failure_stops_without_transfer():
    st=strategy(nursery=replace(NURSERY,cage_volume_m3=2))
    r,s=run((data(),data()),st,config())
    assert s.policy_status.iloc[0]=='capacity_infeasible'
    assert pd.isna(s.transfer_date.iloc[0]) and r.moved_fish.sum()==0
    assert not r.pre_mortality_density_ok.iloc[0]


@pytest.mark.parametrize('changes',[{'transfer_fasting_days':8},{'transfer_weight_g':float('nan')},
                                   {'nursery':OPEN},{'growout':NURSERY}])
def test_invalid_stage_settings_rejected(changes):
    with pytest.raises(ValueError):strategy(**changes)
