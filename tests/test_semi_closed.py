from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_cohort
from aquaculture_model.cohort import check_stocking
from aquaculture_model.growth import potential_gain
from aquaculture_model.mortality import baseline_weekly_mortality
from production_strategies.base import StrategyConfig
from production_strategies.semi_closed import prepare
from test_strategies import fixture_data


def semi(**kwargs):
    values=dict(scenario_id='semi_closed',technology='semi_closed',depth_min_m=1,depth_max_m=2,
                max_density_kg_m3=45,cage_volume_m3=60000)
    values.update(kwargs)
    return StrategyConfig(**values)


def test_remove_all_effects_without_mutating_inputs():
    active,profile=fixture_data()
    before=active.copy(deep=True)
    clean,audit,exposure=prepare(active,profile,semi(),ModelConfig())
    assert len(audit)==3 and audit.outcome.eq('removed').all() and not audit.retained.any() and exposure=={}
    assert clean.intervention_count.sum()==0
    r,_=run_cohort(clean,ModelConfig())
    assert r.treatment_deaths.sum()==0 and r.fasting_days.sum()==0 and r.post_coverage.sum()==0
    potential=[potential_gain(w,t,ModelConfig())[0] for w,t in zip(r.weight_start_g,r.temperature_c)]
    np.testing.assert_allclose(r.weight_end_g-r.weight_start_g,potential)
    pd.testing.assert_frame_equal(active,before)


@pytest.mark.parametrize('method,note',[
    ('ferskvannsbehandling','Omfang: deler av lokaliteten; Antall merder: 2'),
    ('fôrbehandling','Omfang: deler av lokaliteten; Antall merder: 2'),
    ('annen behandling','Omfang: deler av lokaliteten; Antall merder: 2'),
    ('ikke-medikamentell','Omfang: deler av lokaliteten; Antall merder: 2'),
    ('termisk','AGD'),('ferskvannsbehandling','Omfang: hele lokaliteten | AGD')])
def test_every_treatment_week_removed(method,note):
    # No treatments of any kind in a semi-closed unit, freshwater (AGD) and in-feed included.
    active,profile=fixture_data()
    active.loc[0,'intervention_methods']=method
    active.loc[0,'intervention_notes']=note
    data,audit,_=prepare(active,profile,semi(),ModelConfig())
    assert not audit.retained.iloc[0] and data.intervention_count.iloc[0]==0
    assert data.intervention_methods.iloc[0]==''


def test_intake_is_single_depth_and_missing_day_rejected():
    active,profile=fixture_data()
    profile.loc[profile.depth.eq(2),'meanTemp']=12
    data,_,_=prepare(active,profile,semi(depth_min_m=2),ModelConfig())
    assert (data.temperature_celsius==12).all()
    with pytest.raises(ValueError,match='Incomplete'):
        prepare(active,profile[~profile.date.isin(profile.date.unique()[-3:])],semi(depth_min_m=2),ModelConfig())


def test_only_declared_capacity_changes_and_site_limit_still_applies():
    base=ModelConfig()
    cfg=semi().model_config(base)
    assert cfg==replace(base,max_density_kg_m3=45,cage_volume_m3=60000)
    assert base.max_density_kg_m3==25
    # Stocking at exactly 45 kg/m3 is allowed (MAB held high to isolate density).
    at_limit=replace(cfg,site_mab_kg=1e9,initial_weight_g=45*cfg.stocked_cages*60000*1000/cfg.initial_fish)
    check_stocking(at_limit)
    with pytest.raises(ValueError):
        check_stocking(replace(at_limit,initial_weight_g=at_limit.initial_weight_g+1))
    with pytest.raises(ValueError,match='site limit'):
        check_stocking(replace(cfg,site_mab_kg=1))


@pytest.mark.parametrize('kwargs',[{'lice_exposure_power':.5},{'technology':'closed'}])
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):semi(**kwargs)


@pytest.mark.parametrize('value',[0.02,0.10,0.0])
def test_background_mortality_calibrates_over_shared_reference(value):
    cfg=semi(baseline_cycle_mortality=value).model_config(ModelConfig())
    survival=(1-baseline_weekly_mortality(cfg))**cfg.mortality_reference_weeks
    assert survival==pytest.approx(1-value,abs=1e-12)
    assert cfg.mortality_reference_weeks==78
