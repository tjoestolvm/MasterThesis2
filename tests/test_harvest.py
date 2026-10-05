from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.harvest import run_operational, apply_final_harvest


def data(n=4):
    return pd.DataFrame(dict(date=pd.date_range("2024-01-01",periods=n,freq="7D"),
                             temperature_celsius=10,intervention_count=0))


def test_full_clearance_accounts_for_fish_biomass_and_stops():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=4990)
    trajectory=run_simulation(data(),cfg,stop_at_harvest=False,stop_at_constraint=False)
    result,summary=run_operational(data(),cfg)
    assert len(result)==1
    row=result.iloc[0]
    assert summary.policy_status.iloc[0]=="harvested"
    assert row.harvested_fish==trajectory.fish_end.iloc[0]
    assert row.harvested_biomass_kg==row.harvested_fish*row.weight_end_g/1000
    assert row.fish_end==row.biomass_end_kg==row.density_kg_m3==0
    assert row.feed_kg==trajectory.feed_kg.iloc[0]
    assert summary.accounting_residual_fish.iloc[0]==pytest.approx(0,abs=1e-10)
    assert summary.harvest_date.iloc[0]==pd.Timestamp("2024-01-08")


def test_earlier_capacity_failure_retains_live_fish_without_sale():
    cfg=replace(ModelConfig(),site_mab_kg=105000)
    result,summary=run_operational(data(),cfg)
    assert len(result)==1
    assert summary.policy_status.iloc[0]=="capacity_infeasible"
    assert result.harvested_fish.sum()==0 and result.fish_end.iloc[-1]>0
    assert pd.isna(summary.harvest_date.iloc[0])


def test_same_week_threshold_and_capacity_gives_failure_precedence():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=4990,site_mab_kg=500)
    result,summary=run_operational(data(),cfg)
    assert result.harvest_reached.iloc[0]
    assert summary.policy_status.iloc[0]=="capacity_infeasible"
    assert summary.harvested_biomass_kg.iloc[0]==0


def test_pre_mortality_peak_cannot_be_hidden_by_deaths():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=1000,site_mab_kg=105.2,
                fasting_days_thermal=0)
    x=data()
    x.loc[0,"intervention_count"]=1
    x.loc[0,"intervention_methods"]="termisk"
    x.loc[0,"intervention_notes"]="hele lokaliteten"
    result,summary=run_operational(x,cfg)
    assert len(result)==1 and result.mab_ok.iloc[0]
    assert not result.pre_mortality_mab_ok.iloc[0]
    assert summary.policy_status.iloc[0]=="capacity_infeasible"


def test_incomplete_horizon_is_not_harvest_or_infeasibility():
    result,summary=run_operational(data(),ModelConfig())
    assert len(result)==4
    assert summary.policy_status.iloc[0]=="target_not_reached_within_input"
    assert pd.isna(summary.harvest_date.iloc[0])
    np.testing.assert_allclose(result.fish_start,result.fish_end+result.baseline_deaths+result.treatment_deaths+result.harvested_fish)


def test_policy_does_not_mutate_diagnostic_trajectory():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=4990)
    original=run_simulation(data(),cfg,stop_at_harvest=False)
    expected=original.copy(deep=True)
    apply_final_harvest(original,cfg)
    pd.testing.assert_frame_equal(original,expected)


def test_initial_target_requires_separate_initial_clearance_rule():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=5000)
    with pytest.raises(ValueError,match="initial weight"):
        run_operational(data(),cfg)
