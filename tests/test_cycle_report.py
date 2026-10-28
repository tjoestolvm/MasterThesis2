"""Check report accounting and explicit cycle selection on the real scenario."""
import json
from pathlib import Path
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from scenarios.runner import compare
from scenarios.cycle_report import comparison_table, assumptions_table

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def comparison():
    cfg=replace(ModelConfig(),**json.loads((ROOT/'config/scenarios/setup.json').read_text()))
    cfg=replace(cfg,harvest_policy='whole_cohort')
    strategies=[StrategyConfig(**r) for r in json.loads((ROOT/'config/scenarios/strategies.json').read_text())]
    strategies.append(load_staged_strategy(ROOT/'config/scenarios/semi_closed_to_open.json',strategies))
    site=load_site_data(ROOT/'tests/fixtures/naveide/naveide_timeseries.csv',cfg.locality_id)
    profile=pd.read_csv(ROOT/'tests/fixtures/naveide/site_11611_raw.csv',parse_dates=['date'])
    summary,weekly,audit,excluded=compare(site,profile,cfg,strategies,operational=True,cycle_id=5)
    return cfg,strategies,site,profile,summary,weekly,audit


def test_selected_cycle_and_cohort_accounting(comparison):
    cfg,strategies,site,profile,summary,weekly,audit=comparison
    assert set(summary.cycle_id)==set(weekly.cycle_id)==set(audit.cycle_id)=={5}
    assert len(summary)==4
    assert {r['cycle_id'] for r in weekly.attrs['cage_results']}=={5}
    table=comparison_table(weekly,summary)
    np.testing.assert_allclose(table[['harvested_percent','background_deaths_percent','treatment_deaths_percent','remaining_percent']].sum(axis=1),100,atol=1e-10)
    assert table.loc[table.scenario_id.ne('semi_closed'),'remaining_fish'].eq(0).all()
    assert table.loc[table.scenario_id.eq('semi_closed'),'remaining_fish'].eq(0).all()
    assert summary.harvest_operation_count.eq(1).all()
    assert table.harvest_window_status.eq('not_applicable').all()
    growout_cages=summary.set_index('scenario_id').cages.fillna(summary.set_index('scenario_id').get('growout_cages'))
    for scenario_id, group in weekly.groupby('scenario_id'):
        assert group.harvested_fish.gt(0).sum()==1
        assert group.harvest_fasting_cage_count.sum()==growout_cages[scenario_id]
        assert group.weight_end_g.iloc[-1]>=cfg.harvest_weight_g
    assert table.capacity_status.eq('pass').all()
    for s in table.itertuples():
        g=weekly.loc[weekly.scenario_id.eq(s.scenario_id)]
        assert s.retained_treatment_weeks==g.loc[g.treatment_count.gt(0),'date'].nunique()
        assert s.cumulative_feed_t==pytest.approx(g.feed_kg.sum()/1000)
        assert s.harvested_live_biomass_t==pytest.approx(g.harvested_biomass_kg.sum()/1000)
        if s.policy_status == 'harvested':
            assert s.days_to_final_harvest==(g.state_date.iloc[-1]-g.date.iloc[0]).days
        else:
            assert pd.isna(s.days_to_final_harvest)
    with pytest.raises(ValueError,match='not an observed complete cycle'):
        compare(site,profile,cfg,strategies,operational=True,cycle_id=999)


def test_incomplete_report_does_not_invent_final_harvest(comparison):
    *_,summary,weekly,audit=comparison
    summary=summary.copy()
    summary.loc[0,'policy_status']='target_not_reached_within_input'
    table=comparison_table(weekly,summary)
    assert pd.isna(table.final_harvest_date.iloc[0])
    assert pd.isna(table.days_to_final_harvest.iloc[0])


def test_assumptions_use_resolved_configuration(comparison):
    cfg,strategies,*_=comparison
    table=assumptions_table(cfg,strategies).set_index('Parameter')
    assert table.loc['Cages (nursery → receiving for staged)','Semi-closed to open']==f'1 → {cfg.cages}'
    assert table.loc['Initial fish','Conventional']==f'{cfg.initial_fish:,}'
    assert table.loc['Cage volume (m³)','Semi-closed']=='52000'


def test_economic_input_reconciles_with_biology(comparison):
    from scenarios.economic_input import economic_input, COLUMNS
    cfg,strategies,site,profile,summary,weekly,audit=comparison
    data=economic_input(weekly,summary,strategies,cfg)
    assert list(data.columns)==COLUMNS
    by=data.groupby('scenario_id')
    s=summary.set_index('scenario_id')
    np.testing.assert_allclose(by.smolts_stocked.sum()[s.index],s.initial_fish)
    np.testing.assert_allclose(by.harvested_live_biomass_kg.sum()[s.index],s.harvested_biomass_kg)
    np.testing.assert_allclose(by.feed_kg.sum()[s.index],s.cumulative_feed_kg)
    assert (data.treated_biomass_kg>=0).all() and data.loc[data.treatment_count.eq(0),'treated_biomass_kg'].eq(0).all()
    assert set(data.loc[data.scenario_id.eq('semi_closed_to_open'),'stage'])=={'nursery','growout'}
    # 'parts of site' (0.5) on six cages = three treated cages; nursery has one cage.
    full=data.loc[data.stage.eq('full_cycle')]
    cages={s.scenario_id:s.model_config(cfg).cages for s in strategies}
    np.testing.assert_allclose(full.treated_cages,full.treatment_coverage*full.scenario_id.map(cages))
    nursery=data.loc[data.stage.eq('nursery')]
    np.testing.assert_allclose(nursery.treated_cages,nursery.treatment_coverage*1)
