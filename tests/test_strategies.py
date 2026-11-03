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
        intervention_products="",intervention_action_types="ikke-medikamentell",beyond_observed_fallow=False))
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
    a,aa,exposure=prepare(active,profile,strategy(),ModelConfig())
    assert exposure["retained_lice_share"]==pytest.approx(.5)
    assert aa.retained.tolist()==[True,False,True]
    assert a.intervention_count.tolist()==[1,0,0,1]
    pd.testing.assert_frame_equal(active,original)
    for name in ["intervention_methods","intervention_notes","intervention_products","intervention_action_types"]:
        assert a.loc[1,name]==""


def test_removed_episode_removes_all_three_biological_effects():
    active,profile=fixture_data()
    active.loc[1:,"intervention_count"]=0
    active.loc[1:,["intervention_methods","intervention_notes"]]=""
    data,audit,_=prepare(active,profile,strategy(2),ModelConfig())
    assert not audit.retained.iloc[0]
    treated=run_simulation(active,ModelConfig())
    clean=run_simulation(data,ModelConfig())
    assert clean.treatment_deaths.sum()==0
    assert (clean.actual_gain_g==clean.potential_gain_g).all()
    assert treated.treatment_deaths.iloc[0]>0
    assert treated.post_effect_from_previous_week_coverage.iloc[1]>0
    assert clean.fish_end.iloc[-1]>treated.fish_end.iloc[-1]
    assert clean.weight_end_g.iloc[-1]>treated.weight_end_g.iloc[-1]


def test_freshwater_weeks_are_never_removed():
    active,profile=fixture_data()
    active["intervention_methods"]=["ferskvann","termisk | ferskvann","","ferskvann"]
    data,audit,_=prepare(active,profile,strategy(2),ModelConfig())
    assert audit.week_class.eq("freshwater").all() and audit.kept_share.eq(1).all() and audit.retained.all()
    assert data.intervention_count.tolist()==active.intervention_count.tolist()


def test_average_method_weeks_keep_their_freshwater_part():
    # s_eff = s + (1 - s) f, with each week class spread on its own.
    cfg=ModelConfig()
    active,profile=fixture_data()
    active["intervention_count"]=1
    active["intervention_methods"]=["ikke-medikamentell","mekanisk","ikke-medikamentell","ikke-medikamentell"]
    active["intervention_notes"]="hele lokaliteten"
    _,audit,_=prepare(active,profile,strategy(2),cfg)
    s=.25**2
    s_eff=s+(1-s)*cfg.nonmedicinal_average_freshwater_share
    average=audit.loc[audit.week_class.eq("nonmedicinal_average")]
    assert average.kept_share.tolist()==[pytest.approx(s_eff)]*3
    assert average.retained.tolist()==[keep_lice_episode(n,s_eff) for n in (1,2,3)]==[False,False,True]
    known=audit.loc[audit.week_class.eq("known")]
    assert known.kept_share.tolist()==[pytest.approx(s)] and not known.retained.iloc[0]


@pytest.fixture(scope="module")
def historical():
    cfg=ModelConfig()
    site=load_site_data(ROOT/"tests/fixtures/naveide/naveide_timeseries.csv",11611)
    profile=pd.read_csv(ROOT/"tests/fixtures/naveide/site_11611_raw.csv",parse_dates=["date"])
    strategies=[StrategyConfig(**x) for x in json.loads((ROOT/"config/scenarios/strategies.json").read_text())]
    return site, compare(site,profile,cfg,strategies)


def test_historical_matched_periods_reference_and_mass_balance(historical):
    site,(summary,weekly,audit,exclusions)=historical
    assert set(summary.cycle_id)=={4,5}
    assert len(summary)==6
    assert set(summary.scenario_id)=={"conventional","submerged","semi_closed"}
    assert set(exclusions.cycle_id)=={2,3}
    np.testing.assert_allclose(weekly.fish_start,weekly.fish_end+weekly.baseline_deaths+weekly.treatment_deaths+weekly.harvested_fish)
    for _,g in audit.loc[audit.scenario_id.eq("submerged")].groupby(["cycle_id","week_class"]):
        share=g.kept_share.iloc[0]
        assert 0<share<=1
        assert g.retained.tolist()==[keep_lice_episode(n,share) for n in range(1,len(g)+1)]
    assert audit.loc[audit.scenario_id.eq("submerged") & audit.week_class.eq("freshwater"),"retained"].all()
    for cycle in [4,5]:
        rows=summary[summary.cycle_id.eq(cycle)].set_index("scenario_id")
        assert 0<rows.loc["submerged","retained_lice_share"]<1
        assert rows.loc["submerged","cumulative_treatment_deaths"]<rows.loc["conventional","cumulative_treatment_deaths"]
        assert rows.loc["semi_closed","cumulative_treatment_deaths"]==0
        assert rows.loc["submerged","observed_fallow_start"]==rows.loc["conventional","observed_fallow_start"]
