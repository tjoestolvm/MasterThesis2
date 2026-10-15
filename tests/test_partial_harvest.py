from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.harvest import run_operational


def inputs(n=16):
    return pd.DataFrame(dict(date=pd.date_range("2024-01-01",periods=n,freq="7D"),
        temperature_celsius=10,intervention_count=0))


def config(**changes):
    return replace(ModelConfig(),initial_fish=100,initial_weight_g=4000,
        site_mab_kg=405,harvest_policy="capacity_partial",minimum_partial_harvest_weight_g=4000,**changes)


def test_partial_then_final_respects_peak_capacity_and_conserves_fish_and_biomass():
    cfg=config()
    r,s=run_operational(inputs(),cfg)
    assert s.policy_status.iloc[0]=="harvested"
    assert r.partial_harvested_fish.gt(0).sum()>1
    assert r.pre_mortality_mab_ok.all() and r.mab_ok.all()
    assert (r.biomass_before_mortality_kg<=405+1e-9).all()
    assert r.fish_end.iloc[-1]==0
    np.testing.assert_allclose(r.fish_start,r.fish_end+r.harvested_fish+r.baseline_deaths+r.treatment_deaths)
    np.testing.assert_allclose(r.biomass_accounting_residual_kg,0,atol=1e-10)
    assert s.accounting_residual_fish.iloc[0]==pytest.approx(0,abs=1e-10)
    assert s.harvest_mean_weight_kg.iloc[0]==pytest.approx(r.harvested_biomass_kg.sum()/r.harvested_fish.sum())
    assert len(r)<len(inputs())


def test_start_week_removed_fish_do_not_grow_feed_or_die():
    cfg=config()
    x=inputs(1)
    x["intervention_count"]=1
    x["intervention_methods"]="termisk"
    x["intervention_notes"]="hele lokaliteten"
    cfg=replace(cfg,fasting_days_thermal=0)
    r,s=run_operational(x,cfg)
    row=r.iloc[0]
    assert row.partial_harvested_fish>0
    assert row.partial_harvested_biomass_kg==pytest.approx(row.partial_harvested_fish*4)
    assert row.partial_harvest_date==row.date
    from aquaculture_model.table_growth import fcr_at
    fcr=fcr_at((row.weight_start_g+row.weight_end_g)/2,cfg)
    assert row.feed_kg==pytest.approx(row.fish_after_partial_harvest*row.actual_gain_g/1000*fcr)
    assert row.baseline_deaths==pytest.approx(row.fish_after_partial_harvest*row.baseline_mortality_rate)
    assert row.treatment_deaths==pytest.approx((row.fish_after_partial_harvest-row.baseline_deaths)*row.treatment_mortality_rate)
    assert row.projected_biomass_without_partial_harvest_kg>cfg.site_mab_kg


def test_below_minimum_is_infeasible_not_silently_harvested():
    cfg=replace(config(),initial_weight_g=3999)
    r,s=run_operational(inputs(),cfg)
    assert len(r)==1 and s.policy_status.iloc[0]=="capacity_infeasible"
    assert r.harvested_fish.sum()==0


def test_density_can_trigger_harvest_independently_of_mab():
    cfg=replace(config(),site_mab_kg=10000,max_density_kg_m3=405/(8*60806))
    r,s=run_operational(inputs(2),cfg)
    assert r.partial_harvested_fish.gt(0).all()
    assert r.pre_mortality_density_ok.all()


def test_no_capacity_pressure_matches_final_only_policy():
    cfg=replace(config(),site_mab_kg=10000)
    a,sa=run_operational(inputs(),cfg)
    b,sb=run_operational(inputs(),replace(cfg,harvest_policy="final_only"))
    assert a.partial_harvested_fish.sum()==0
    for col in ["weight_end_g","fish_end","feed_kg","baseline_deaths","treatment_deaths","harvested_biomass_kg"]:
        np.testing.assert_allclose(a[col],b[col],rtol=1e-13,atol=1e-10)
    assert sa.harvest_date.iloc[0]==sb.harvest_date.iloc[0]


@pytest.mark.parametrize("minimum",[0,-1,5001,float("nan")])
def test_invalid_minimum_rejected(minimum):
    with pytest.raises(ValueError,match="Minimum partial"):
        run_operational(inputs(),replace(config(),minimum_partial_harvest_weight_g=minimum))


def test_short_input_can_have_partial_harvest_without_final_clearance():
    r,s=run_operational(inputs(1),config())
    assert s.policy_status.iloc[0]=="target_not_reached_within_input"
    assert s.harvested_biomass_kg.iloc[0]>0
    assert s.remaining_fish.iloc[0]>0
    assert pd.isna(s.harvest_date.iloc[0])


def test_selected_operational_weight_range():
    cfg=replace(ModelConfig(),initial_fish=100,initial_weight_g=4500,
                site_mab_kg=455,harvest_policy="capacity_partial",harvest_weight_g=5500)
    r,s=run_operational(inputs(),cfg)
    assert cfg.minimum_partial_harvest_weight_g==4500
    assert (r.loc[r.partial_harvested_fish.gt(0),"weight_start_g"]>=4500).all()
    assert s.policy_status.iloc[0]=="harvested"
    assert r.weight_end_g.iloc[-1]>=5500
    assert r.weight_end_g.iloc[-2]<5500
    assert ModelConfig().harvest_weight_g==5000  # historical reference stays intact
