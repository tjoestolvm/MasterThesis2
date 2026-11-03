"""Check report accounting and explicit cycle selection on the real scenario."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategies
from scenarios.runner import compare
from scenarios.cycle_report import comparison_table

ROOT=Path(__file__).resolve().parents[1]
STAGED={'sc_1kg_open','sc_2kg_open','sc_1kg_submerged','sc_2kg_submerged'}


@pytest.fixture(scope='module')
def comparison():
    cfg=ModelConfig()
    strategies=[StrategyConfig(**r) for r in json.loads((ROOT/'config/scenarios/strategies.json').read_text())]
    strategies+=load_staged_strategies(ROOT/'config/scenarios/staged.json',strategies)
    site=load_site_data(ROOT/'tests/fixtures/naveide/naveide_timeseries.csv',cfg.locality_id)
    profile=pd.read_csv(ROOT/'tests/fixtures/naveide/site_11611_raw.csv',parse_dates=['date'])
    summary,weekly,audit,excluded=compare(site,profile,cfg,strategies,cycle_id=5)
    return cfg,strategies,site,profile,summary,weekly,audit


def test_selected_cycle_and_cohort_accounting(comparison):
    cfg,strategies,site,profile,summary,weekly,audit=comparison
    assert set(summary.cycle_id)==set(weekly.cycle_id)==set(audit.cycle_id)=={5}
    assert set(summary.scenario_id)=={'conventional','submerged','semi_closed'}|STAGED
    assert summary.policy_status.eq('harvested').all()
    table=comparison_table(weekly,summary)
    np.testing.assert_allclose(table[['harvested_percent','background_deaths_percent','treatment_deaths_percent']].sum(axis=1),100,atol=1e-10)
    for scenario_id, group in weekly.groupby('scenario_id'):
        assert group.harvested_fish.gt(0).sum()==1
        assert group.weight_end_g.iloc[-1]>=cfg.harvest_weight_g
    assert table.capacity_status.eq('pass').all()
    # Split at 3 kg in the single-stage open and submerged cages; staged cohorts are transferred instead.
    t=table.set_index('scenario_id')
    assert t.loc[['conventional','submerged'],'split_weight_kg'].ge(3).all()
    assert t.loc[['semi_closed',*STAGED],'split_date'].isna().all()
    assert t.loc[list(STAGED),'transfer_date'].notna().all()
    for s in table.itertuples():
        g=weekly.loc[weekly.scenario_id.eq(s.scenario_id)]
        assert s.treatment_weeks==g.loc[g.treatment_count.gt(0),'date'].nunique()
        assert s.cumulative_feed_t==pytest.approx(g.feed_kg.sum()/1000)
        assert s.harvested_live_biomass_t==pytest.approx(g.harvested_biomass_kg.sum()/1000)
        assert s.days_to_harvest==(g.state_date.iloc[-1]-g.date.iloc[0]).days
    assert t.loc['semi_closed','treatment_weeks']==0
    with pytest.raises(ValueError,match='not an observed complete cycle'):
        compare(site,profile,cfg,strategies,cycle_id=999)


def test_incomplete_report_does_not_invent_harvest(comparison):
    *_,summary,weekly,audit=comparison
    summary=summary.copy()
    summary.loc[0,'policy_status']='target_not_reached_within_input'
    table=comparison_table(weekly,summary)
    assert pd.isna(table.harvest_date.iloc[0])
    assert pd.isna(table.days_to_harvest.iloc[0])


def test_economic_input_reconciles_with_biology(comparison):
    from scenarios.economic_input import economic_input, COLUMNS
    cfg,strategies,site,profile,summary,weekly,audit=comparison
    data=economic_input(weekly,summary,strategies)
    assert list(data.columns)==COLUMNS
    by=data.groupby('scenario_id')
    s=summary.set_index('scenario_id')
    np.testing.assert_allclose(by.smolts_stocked.sum()[s.index],s.initial_fish)
    np.testing.assert_allclose(by.harvested_live_biomass_kg.sum()[s.index],s.harvested_biomass_kg)
    np.testing.assert_allclose(by.feed_kg.sum()[s.index],s.cumulative_feed_kg)
    np.testing.assert_allclose(by.moved_biomass_kg.sum()[s.index],weekly.groupby('scenario_id').moved_biomass_kg.sum()[s.index])
    assert (data.treated_biomass_kg>=0).all() and data.loc[data.treatment_count.eq(0),'treated_biomass_kg'].eq(0).all()
    for scenario_id in STAGED:
        assert set(data.loc[data.scenario_id.eq(scenario_id),'stage'])=={'nursery','growout'}
    # Well-boat moves: half the cohort at the split, the whole cohort at the transfer, none in semi-closed.
    moved=by.moved_biomass_kg.sum()
    assert moved['semi_closed']==0 and (moved[['conventional','submerged',*STAGED]]>0).all()
    transfer=data.loc[data.stage.eq('nursery')].groupby('scenario_id').moved_biomass_kg.sum()
    np.testing.assert_allclose(transfer[list(STAGED)],moved[list(STAGED)])
