from dataclasses import replace
from pathlib import Path
import json
import pandas as pd
import numpy as np
import pytest
from aquaculture_model import ModelConfig, run_simulation, validate_cycles
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig, weekly_depth_temperature
from production_strategies.submerged import prepare
from scenarios.runner import compare

ROOT=Path(__file__).resolve().parents[1]


def strategy(parity=0):
    return StrategyConfig("test","submerged","preventlice",1,2,parity,True,60,True)


def fixture_data():
    active=pd.DataFrame(dict(date=pd.date_range("2020-01-06",periods=4,freq="7D"),
        temperature_celsius=10,intervention_count=[1,2,0,1],
        intervention_methods=["mekanisk","termisk | mekanisk","","mekanisk"],
        intervention_notes=["hele lokaliteten","hele lokaliteten | hele lokaliteten","","hele lokaliteten"],
        intervention_products="",intervention_action_types="ikke-medikamentell"))
    profile=pd.DataFrame([(d,z,10.) for d in pd.date_range("2020-01-06",periods=28) for z in [1,2]],columns=["date","depth","meanTemp"])
    return active,profile


def test_depth_exposure_allows_at_most_two_missing_days_per_week():
    active,profile=fixture_data()
    profile.loc[profile.depth.eq(2),"meanTemp"]=12
    assert weekly_depth_temperature(profile,active.date,1,2).tolist()==[11]*4
    # A day missing at one depth is an incomplete day; the week is the mean of its complete days.
    assert weekly_depth_temperature(profile.iloc[1:],active.date,1,2).tolist()==[11]*4
    first_days=profile.date.unique()[:3]
    with pytest.raises(ValueError,match="Incomplete"):
        weekly_depth_temperature(profile[~profile.date.isin(first_days)],active.date,1,2)
    with pytest.raises(ValueError,match="Duplicate"):
        weekly_depth_temperature(pd.concat([profile,profile.iloc[:1]]),active.date,1,2)


def test_complementary_schedules_preserve_whole_episodes_and_source():
    active,profile=fixture_data()
    original=active.copy(deep=True)
    a,aa=prepare(active,profile,strategy(0),ModelConfig())
    b,ab=prepare(active,profile,strategy(1),ModelConfig())
    assert aa.retained.tolist()==[True,False,True]
    assert ab.retained.tolist()==[False,True,False]
    assert a.intervention_count.tolist()==[1,0,0,1]
    assert b.intervention_count.tolist()==[0,2,0,0]
    pd.testing.assert_frame_equal(active,original)
    for name in ["intervention_methods","intervention_notes","intervention_products","intervention_action_types"]:
        assert a.loc[1,name]==""


def test_removed_episode_removes_all_three_biological_effects():
    active,profile=fixture_data()
    active.loc[1:,"intervention_count"]=0
    active.loc[1:,["intervention_methods","intervention_notes"]]=""
    data,audit=prepare(active,profile,strategy(1),ModelConfig())
    treated=run_simulation(active,ModelConfig())
    clean=run_simulation(data,ModelConfig())
    assert clean.treatment_deaths.sum()==0
    assert (clean.actual_gain_g==clean.potential_gain_g).all()
    assert treated.treatment_deaths.iloc[0]>0
    assert treated.post_effect_from_previous_week_coverage.iloc[1]>0
    assert clean.fish_end.iloc[-1]>treated.fish_end.iloc[-1]
    assert clean.weight_end_g.iloc[-1]>treated.weight_end_g.iloc[-1]


@pytest.mark.parametrize("method,note",[("mekanisk","AGD"),("ferskvann","Omfang: hele lokaliteten | AGD")])
def test_uncertain_or_non_lice_episodes_are_retained(method,note):
    active,profile=fixture_data()
    active.loc[0,"intervention_methods"]=method
    active.loc[0,"intervention_notes"]=note
    data,audit=prepare(active,profile,strategy(1),ModelConfig())
    assert not audit.eligible.iloc[0] and audit.retained.iloc[0]
    assert data.intervention_count.iloc[0]==1


def test_indication_assumption_must_be_explicit():
    active,profile=fixture_data()
    data,audit=prepare(active,profile,replace(strategy(),assume_reported_delousing_indication=False),ModelConfig())
    assert audit.retained.all() and not audit.eligible.any()


@pytest.fixture(scope="module")
def historical():
    cfg=ModelConfig()
    site=load_site_data(ROOT/"tests/fixtures/naveide/naveide_timeseries.csv",11611)
    profile=pd.read_csv(ROOT/"tests/fixtures/naveide/site_11611_raw.csv",parse_dates=["date"])
    # Regression of the earlier setup: semi-closed shared the site cage count; submerged used alternate episodes.
    strategies=[replace(StrategyConfig(**x),cages=None,lice_exposure_power=None,retained_episode_parity=1 if x['technology']=='submerged' else None) for x in json.loads((ROOT/"config/scenarios/strategies.json").read_text())]
    return site, compare(site,profile,cfg,strategies)


def test_historical_matched_periods_reference_and_mass_balance(historical):
    site,(summary,weekly,audit,exclusions)=historical
    assert set(summary.cycle_id)=={4,5}
    assert len(summary)==6
    assert set(summary.scenario_id)=={"conventional_matched","submerged","semi_closed"}
    assert set(exclusions.cycle_id)=={2,3}
    np.testing.assert_allclose(weekly.fish_start,weekly.fish_end+weekly.baseline_deaths+weekly.treatment_deaths)
    for _,g in audit.loc[audit.scenario_id.eq("submerged")].groupby("cycle_id"):
        assert g.retained.tolist()==[n % 2 == 0 for n in g.eligible_episode_number]
    for cycle in [4,5]:
        rows=summary[summary.cycle_id.eq(cycle)].set_index("scenario_id")
        assert rows.loc["submerged","cumulative_treatment_deaths"]<rows.loc["conventional_matched","cumulative_treatment_deaths"]
        assert rows.loc["submerged","observed_fallow_start"]==rows.loc["conventional_matched","observed_fallow_start"]


def test_selected_partial_harvest_policy_on_naveide():
    cfg=ModelConfig()
    cfg=replace(cfg,harvest_policy="capacity_partial",harvest_weight_g=cfg.operational_harvest_weight_g)
    site=load_site_data(ROOT/"tests/fixtures/naveide/naveide_timeseries.csv",11611)
    profile=pd.read_csv(ROOT/"tests/fixtures/naveide/site_11611_raw.csv",parse_dates=["date"])
    settings=[StrategyConfig(**x) for x in json.loads((ROOT/"config/scenarios/strategies.json").read_text())]
    settings = [s for s in settings if s.technology != "semi_closed"]  # legacy two-strategy policy regression
    summary,weekly,_,_=compare(site,profile,cfg,settings,operational=True)
    assert (summary.loc[summary.cycle_id.eq(5),"policy_status"]=="harvested").all()
    assert (summary.loc[summary.cycle_id.eq(4),"policy_status"]=="target_not_reached_within_input").all()
    assert not weekly.policy_capacity_violation.any()
    assert weekly.pre_mortality_mab_ok.all() and weekly.pre_mortality_density_ok.all()
    partial=weekly.loc[weekly.partial_harvested_fish.gt(0)]
    assert (partial.weight_start_g>=4500).all()
    np.testing.assert_allclose(summary.accounting_residual_fish,0,atol=1e-8)
    np.testing.assert_allclose(weekly.biomass_accounting_residual_kg,0,atol=1e-8)
