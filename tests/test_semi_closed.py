from dataclasses import replace
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from production_strategies.base import StrategyConfig
from production_strategies.semi_closed import prepare
from aquaculture_model.constraints import constraint_status
from test_strategies import fixture_data


def semi(**kwargs):
    values=dict(scenario_id='semi_closed',technology='semi_closed',depth_min_m=1,depth_max_m=2,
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
                                 {'lice_exposure_power':.5},{'depth_min_m':0}])
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):semi(**kwargs)

@pytest.mark.parametrize('value',[0.02,0.10,0.0])
def test_background_mortality_calibrates_over_shared_reference(value):
    import numpy as np
    from aquaculture_model.mortality import baseline_weekly_mortality
    base=ModelConfig()
    cfg=semi(baseline_cycle_mortality=value).model_config(base)
    survival=np.prod([1-baseline_weekly_mortality(t,cfg) for t in range(cfg.mortality_reference_weeks)])
    assert survival==pytest.approx(1-value,abs=1e-12)
    assert base.baseline_cycle_mortality==pytest.approx(1 - (1 - base.baseline_monthly_mortality) ** (78 * 7 / (365.25 / 12)))
    assert cfg.mortality_reference_weeks==78


@pytest.mark.parametrize('value',[-0.01,1,1.1,float('nan'),float('inf')])
def test_invalid_mortality_override_rejected(value):
    with pytest.raises(ValueError,match='baseline_cycle_mortality'):
        semi(baseline_cycle_mortality=value)
