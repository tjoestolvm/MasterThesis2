from dataclasses import replace
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from production_strategies.base import StrategyConfig
from production_strategies.semi_closed import prepare
from aquaculture_model.constraints import constraint_status
from test_strategies import fixture_data


def semi(**kwargs):
    values=dict(scenario_id='semi_closed',technology='semi_closed',temperature_source='preventlice',
                depth_min_m=1,depth_max_m=2,assume_reported_delousing_indication=True,
                max_density_kg_m3=45,cage_volume_m3=60000)
    values.update(kwargs)
    return StrategyConfig(**values)


def test_remove_all_eligible_effects_without_mutating_inputs():
    active,profile=fixture_data()
    before=active.copy(deep=True)
    clean,audit=prepare(active,profile,semi(),ModelConfig())
    assert audit.eligible.all() and not audit.retained.any()
    assert clean.intervention_count.sum()==0
    r=run_simulation(clean,ModelConfig())
    assert r.treatment_deaths.sum()==0 and r.fasting_days.sum()==0
    assert r.post_effect_from_previous_week_coverage.sum()==0
    assert (r.actual_gain_g==r.potential_gain_g).all()
    pd.testing.assert_frame_equal(active,before)


@pytest.mark.parametrize('method,note',[('termisk','AGD'),('ferskvannsbehandling','Omfang: hele lokaliteten | AGD')])
def test_non_lice_treatment_retained(method,note):
    active,profile=fixture_data()
    active.loc[0,'intervention_methods']=method
    active.loc[0,'intervention_notes']=note
    data,audit=prepare(active,profile,semi(),ModelConfig())
    assert audit.retained.iloc[0] and data.intervention_count.iloc[0]==1


@pytest.mark.parametrize('method',['ferskvannsbehandling','fôrbehandling','annen behandling','ikke-medikamentell'])
def test_every_reported_lice_treatment_removed(method):
    # The reports are measures against salmon lice, whatever the method.
    active,profile=fixture_data()
    active.loc[0,'intervention_methods']=method
    active.loc[0,'intervention_notes']='Omfang: deler av lokaliteten; Antall merder: 2'
    data,audit=prepare(active,profile,semi(),ModelConfig())
    assert audit.eligible.iloc[0] and not audit.retained.iloc[0] and data.intervention_count.iloc[0]==0


def test_intake_is_single_depth_and_missing_day_rejected():
    active,profile=fixture_data()
    profile.loc[profile.depth.eq(2),'meanTemp']=12
    data,_=prepare(active,profile,semi(depth_min_m=2),ModelConfig())
    assert (data.temperature_celsius==12).all()
    with pytest.raises(ValueError,match='Incomplete'):
        prepare(active,profile[~profile.date.isin(profile.date.unique()[-3:])],semi(depth_min_m=2),ModelConfig())


def test_only_declared_capacity_changes_and_mab_still_applies():
    base=ModelConfig()
    cfg=semi().model_config(base)
    assert cfg==replace(base,max_density_kg_m3=45,cage_volume_m3=60000)
    assert base.max_density_kg_m3==25
    # Hold MAB high only to isolate per-cage density in this constraint test.
    cfg=replace(cfg,site_mab_kg=1e9)
    status=constraint_status(8*60000*45/5,5000,cfg)
    assert status['density_ok']
    assert not constraint_status(8*60000*45/5+1,5000,cfg)['density_ok']
    assert not constraint_status(700000,5000,semi().model_config(base))['mab_ok']


@pytest.mark.parametrize('kwargs',[{'max_density_kg_m3':-1},{'cage_volume_m3':float('nan')},
                                 {'retained_episode_parity':1},{'adequate_oxygen_assumed':False}])
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):semi(**kwargs)

def test_full_cycle_operational_semiclosed_preserves_shared_policy_and_reports_failure():
    import json
    from pathlib import Path
    from aquaculture_model.io import load_site_data
    from scenarios.runner import compare
    root=Path(__file__).resolve().parents[1]
    # Regression of the earlier setup: semi-closed shared the site cage count.
    settings=[replace(StrategyConfig(**x),cages=None,lice_exposure_power=None,retained_episode_parity=1 if x['technology']=='submerged' else None,
                      **({'cage_volume_m3':60000} if x['technology']=='semi_closed' else {})) for x in json.loads((root/'config/scenarios/strategies.json').read_text())]  # earlier 60,000 m3 unit
    cfg=replace(ModelConfig(),harvest_policy='cage_by_cage',harvest_weight_g=5500,harvest_fasting_degree_days=None)
    site=load_site_data(root/'tests/fixtures/naveide/naveide_timeseries.csv',11611)
    profile=pd.read_csv(root/'tests/fixtures/naveide/site_11611_raw.csv',parse_dates=['date'])
    summary,weekly,audit,_=compare(site,profile,cfg,settings,operational=True)
    semi_summary=summary.loc[summary.scenario_id.eq('semi_closed')].set_index('cycle_id')
    assert (semi_summary.max_density_kg_m3==45).all()
    assert (semi_summary.cage_volume_m3==60000).all()
    assert (semi_summary.baseline_cycle_mortality==0.02).all()
    assert semi_summary.loc[5,'policy_status']=='capacity_infeasible'
    assert semi_summary.loc[5,'harvest_operation_count']==0
    assert semi_summary.loc[5,'occupied_cages']==8
    assert pd.isna(semi_summary.loc[5,'harvest_date'])
    rows=weekly.loc[weekly.scenario_id.eq('semi_closed')]
    assert not rows.pre_mortality_mab_ok.all() and rows.pre_mortality_density_ok.all()
    assert rows.harvest_cage_count.max()==0 and rows.treatment_deaths.sum()==0
    assert abs(semi_summary.accounting_residual_fish).max()<1e-8
    assert summary.loc[summary.scenario_id.eq('conventional_matched') & summary.cycle_id.eq(5),'policy_status'].eq('harvested').all()
    assert summary.loc[summary.scenario_id.eq('submerged') & summary.cycle_id.eq(5),'policy_status'].eq('harvest_window_infeasible').all()

@pytest.mark.parametrize('value',[0.02,0.10,0.0])
def test_background_mortality_calibrates_over_shared_reference(value):
    import numpy as np
    from aquaculture_model.mortality import baseline_weekly_mortality
    base=ModelConfig()
    cfg=semi(baseline_cycle_mortality=value).model_config(base)
    survival=np.prod([1-baseline_weekly_mortality(t,cfg) for t in range(cfg.mortality_reference_weeks)])
    assert survival==pytest.approx(1-value,abs=1e-12)
    assert base.baseline_cycle_mortality==pytest.approx(1 - (1 - base.baseline_monthly_mortality) ** (78 * 7 / (365.25 / 12)))
    assert cfg.mortality_reference_weeks==78 and cfg.mortality_profile==base.mortality_profile


@pytest.mark.parametrize('value',[-0.01,1,1.1,float('nan'),float('inf')])
def test_invalid_mortality_override_rejected(value):
    with pytest.raises(ValueError,match='baseline_cycle_mortality'):
        semi(baseline_cycle_mortality=value)

def test_selected_six_cage_setup_reports_semi_closed_window_failure():
    import json
    from pathlib import Path
    from aquaculture_model.io import load_site_data
    from scenarios.runner import compare
    root=Path(__file__).resolve().parents[1]
    setup={**json.loads((root/'config/scenarios/setup.json').read_text()),'initial_fish':600000,'cages':6}  # earlier site cohort
    cfg=replace(ModelConfig(),**setup,harvest_policy='cage_by_cage',harvest_weight_g=5500,harvest_fasting_degree_days=None)
    # Regression of the earlier setup: semi-closed shared the site cage count.
    strategies=[replace(StrategyConfig(**s),cages=None,lice_exposure_power=None,retained_episode_parity=1 if s['technology']=='submerged' else None,
                        **({'cage_volume_m3':60000} if s['technology']=='semi_closed' else {})) for s in json.loads((root/'config/scenarios/strategies.json').read_text())]
    site=load_site_data(root/'tests/fixtures/naveide/naveide_timeseries.csv',11611)
    profile=pd.read_csv(root/'tests/fixtures/naveide/site_11611_raw.csv',parse_dates=['date'])
    summary,weekly,_,_=compare(site,profile,cfg,strategies,operational=True)
    assert (summary.initial_fish==600000).all() and (summary.cages==6).all()
    complete=summary.loc[summary.cycle_id.eq(5)]
    semi_row=complete.loc[complete.scenario_id.eq('semi_closed')].iloc[0]
    assert semi_row.policy_status=='harvest_window_infeasible'
    assert semi_row.harvest_operation_count==5 and semi_row.remaining_fish>0
    others=complete.loc[complete.scenario_id.ne('semi_closed')]
    assert others.policy_status.eq('harvested').all()
    assert others.harvest_operation_count.eq(6).all()
    assert others.remaining_fish.eq(0).all()
    assert weekly.pre_mortality_mab_ok.all() and weekly.pre_mortality_density_ok.all()
    assert abs(summary.accounting_residual_fish).max()<1e-8
    assert ModelConfig().initial_fish==690000 and ModelConfig().cages==8
