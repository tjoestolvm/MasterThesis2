from dataclasses import replace
from pathlib import Path
import json
import pandas as pd
import numpy as np
import pytest
from aquaculture_model import ModelConfig, run_simulation
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig, weekly_depth_temperature
from production_strategies.submerged import prepare, keep_lice_episode
from scenarios.runner import compare

ROOT=Path(__file__).resolve().parents[1]


def strategy(power=.5):
    # Lice density 0.25 at 2 m relative to 1 m: R = 0.25, so power 0.5 keeps every other
    # eligible episode (1, 3, ...) and power 2 keeps the share 0.0625.
    return StrategyConfig("test","submerged",2,2,lice_exposure_power=power,
                          lice_reference_depth_min_m=1,lice_reference_depth_max_m=1)


def fixture_data():
    active=pd.DataFrame(dict(date=pd.date_range("2020-01-06",periods=4,freq="7D"),
        temperature_celsius=10,intervention_count=[1,2,0,1],
        intervention_methods=["mekanisk","termisk | mekanisk","","mekanisk"],
        intervention_notes=["hele lokaliteten","hele lokaliteten | hele lokaliteten","","hele lokaliteten"],
        intervention_products="",intervention_action_types="ikke-medikamentell"))
    profile=pd.DataFrame([(d,z,10.,1. if z==1 else .25) for d in pd.date_range("2020-01-06",periods=28) for z in [1,2]],
                         columns=["date","depth","meanTemp","meanCopDensity"])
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


def test_lice_share_schedule_preserves_whole_episodes_and_source():
    active,profile=fixture_data()
    original=active.copy(deep=True)
    a,aa=prepare(active,profile,strategy(),ModelConfig())
    assert aa.retained_lice_share.iloc[0]==pytest.approx(.5)
    assert aa.retained.tolist()==[True,False,True]
    assert a.intervention_count.tolist()==[1,0,0,1]
    pd.testing.assert_frame_equal(active,original)
    for name in ["intervention_methods","intervention_notes","intervention_products","intervention_action_types"]:
        assert a.loc[1,name]==""


def test_removed_episode_removes_all_three_biological_effects():
    active,profile=fixture_data()
    active.loc[1:,"intervention_count"]=0
    active.loc[1:,["intervention_methods","intervention_notes"]]=""
    data,audit=prepare(active,profile,strategy(2),ModelConfig())
    assert not audit.retained.iloc[0]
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
    data,audit=prepare(active,profile,strategy(2),ModelConfig())
    assert not audit.eligible.iloc[0] and audit.retained.iloc[0]
    assert data.intervention_count.iloc[0]==1


@pytest.fixture(scope="module")
def historical():
    cfg=replace(ModelConfig(),**json.loads((ROOT/"config/scenarios/setup.json").read_text()))
    site=load_site_data(ROOT/"tests/fixtures/naveide/naveide_timeseries.csv",11611)
    profile=pd.read_csv(ROOT/"tests/fixtures/naveide/site_11611_raw.csv",parse_dates=["date"])
    strategies=[StrategyConfig(**x) for x in json.loads((ROOT/"config/scenarios/strategies.json").read_text())]
    return site, compare(site,profile,cfg,strategies)


def test_historical_matched_periods_reference_and_mass_balance(historical):
    site,(summary,weekly,audit,exclusions)=historical
    assert set(summary.cycle_id)=={4,5}
    assert len(summary)==6
    assert set(summary.scenario_id)=={"conventional_matched","submerged","semi_closed"}
    assert set(exclusions.cycle_id)=={2,3}
    np.testing.assert_allclose(weekly.fish_start,weekly.fish_end+weekly.baseline_deaths+weekly.treatment_deaths+weekly.harvested_fish)
    for _,g in audit.loc[audit.scenario_id.eq("submerged") & audit.eligible].groupby("cycle_id"):
        share=g.retained_lice_share.iloc[0]
        assert 0<share<1
        assert g.retained.tolist()==[keep_lice_episode(n,share) for n in g.eligible_episode_number]
    for cycle in [4,5]:
        rows=summary[summary.cycle_id.eq(cycle)].set_index("scenario_id")
        assert rows.loc["submerged","cumulative_treatment_deaths"]<rows.loc["conventional_matched","cumulative_treatment_deaths"]
        assert rows.loc["semi_closed","cumulative_treatment_deaths"]==0
        assert rows.loc["submerged","observed_fallow_start"]==rows.loc["conventional_matched","observed_fallow_start"]
