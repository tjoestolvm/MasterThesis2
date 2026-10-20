from dataclasses import replace
import math
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation, validate_cycles
from aquaculture_model.io import load_site_data
from aquaculture_model.mortality import treatment_mortality_probability
from aquaculture_model.treatments import treatment_events


def events(methods='termisk behandling', products='', notes='hele lokaliteten', count=1):
    return treatment_events(pd.Series(dict(intervention_methods=methods,
        intervention_products=products, intervention_notes=notes, intervention_count=count)), ModelConfig())


@pytest.mark.parametrize('method,product,rate', [
    ('termisk', '', .000766), ('mekanisk', '', .000646),
    ('ferskvann', '', .0000905), ('badebehandling', 'Hydrogenperoksid', .000727),
    ('badebehandling', 'Azamethiphos', .0000105),
])
def test_published_rates_converted_to_seven_day_loss(method, product, rate):
    assert treatment_mortality_probability(events(method, product), ModelConfig()) == pytest.approx(1-math.exp(-7*rate))


def test_coverage_and_paired_max_without_cross_combining_severity():
    cfg = ModelConfig()
    e = events('termisk | ferskvann', notes='Antall merder: 2 | hele lokaliteten', count=2)
    thermal = 1-math.exp(-7*.000766)
    assert treatment_mortality_probability(e, cfg) == pytest.approx(.25*thermal)
    assert treatment_mortality_probability(e + e, cfg) == treatment_mortality_probability(e, cfg)
    assert treatment_mortality_probability(events(notes='Antall merder: 0'), cfg) == 0
    assert treatment_mortality_probability([], cfg) == 0


@pytest.mark.parametrize('methods,products,count,categories', [
    ('mekanisk | badebehandling', 'Hydrogenperoksid', 2, ['mechanical','hydrogen_peroxide']),
    ('badebehandling', 'Azamethiphos | Deltamethrin', 1, ['medicinal']),
    # '*': unresolved method or product, counted as mechanical and flagged (user decision 2026-10-20).
    ('badebehandling', 'Azamethiphos | Hydrogenperoksid', 1, ['mechanical*']),
    ('badebehandling | badebehandling', 'Hydrogenperoksid | Deltamethrin', 2, ['mechanical*','mechanical*']),
    ('fôrbehandling | badebehandling', 'Emamectin benzoat | Deltamethrin', 2, ['feed','mechanical*']),
    ('badebehandling', 'Annet virkestoff', 1, ['mechanical*']),
    ('badebehandling', '', 1, ['mechanical*']),
    ('annen behandling', '', 1, ['mechanical*']),
])
def test_product_mapping_does_not_assume_positional_alignment(methods, products, count, categories):
    e = events(methods, products, count=count)
    assert [x['mortality_category'] for x in e] == [c.rstrip('*') for c in categories]
    assert [x['assumed_mechanical'] for x in e] == [c.endswith('*') for c in categories]
    assert all(x['mortality_unresolved_reason'] for x in e if x['assumed_mechanical'])


@pytest.mark.parametrize('changes', [
    {'mortality_daily_thermal': -1}, {'mortality_daily_thermal': float('nan')},
    {'mortality_daily_medicinal': float('inf')}, {'treatment_mortality_days': 0},
    {'treatment_mortality_mode': 'bad'}, {'treatment_mortality_rate': .1},
    {'treatment_mortality_mode': 'legacy', 'treatment_mortality_rate': 1.1},
])
def test_invalid_mortality_configuration_rejected(changes):
    with pytest.raises(ValueError):
        treatment_mortality_probability([], replace(ModelConfig(), **changes))


def test_end_week_deaths_feed_and_no_carryover_mortality():
    data = pd.DataFrame(dict(date=pd.date_range('2020-01-06', periods=3, freq='7D'),
        temperature_celsius=10, intervention_count=[1,0,0],
        intervention_methods=['termisk','',''], intervention_notes=['hele lokaliteten','','']))
    cfg = ModelConfig()
    result = run_simulation(data, cfg)
    first = result.iloc[0]
    assert first.treatment_deaths == pytest.approx(first.fish_start*(1-first.baseline_mortality_rate)*(1-math.exp(-7*.000766)))
    np.testing.assert_allclose(result.fish_end, result.fish_start-result.baseline_deaths-result.treatment_deaths)
    assert (result.treatment_deaths.iloc[1:] == 0).all()
    legacy = run_simulation(data, replace(cfg, treatment_mortality_mode='legacy'))
    np.testing.assert_array_equal(result.weight_end_g, legacy.weight_end_g)
    assert result.feed_kg.iloc[0] == legacy.feed_kg.iloc[0]
    assert (result.feed_kg.iloc[1:] < legacy.feed_kg.iloc[1:]).all()


def test_pre_mortality_diagnostic_does_not_change_stopping_policy():
    cfg = replace(ModelConfig(), initial_fish=100, initial_weight_g=1000, site_mab_kg=106.5,
                  max_density_kg_m3=106.5/(8*60806), fasting_days_thermal=0)
    data = pd.DataFrame(dict(date=[pd.Timestamp('2020-01-06')], temperature_celsius=[10],
        intervention_count=[1], intervention_methods=['termisk'], intervention_notes=['hele lokaliteten']))
    row = run_simulation(data,cfg).iloc[0]
    assert not row.pre_mortality_mab_ok and row.mab_ok
    assert not row.pre_mortality_density_ok and row.density_ok


def test_historical_growth_unchanged_and_summary_death_balance():
    root = Path(__file__).resolve().parents[1]
    data = load_site_data(root/'data/lusekoordinering/naveide_timeseries.csv',11611)
    result,summary = validate_cycles(data,ModelConfig())
    legacy,old_summary = validate_cycles(data,replace(ModelConfig(),treatment_mortality_mode='legacy'))
    np.testing.assert_array_equal(result.weight_end_g,legacy.weight_end_g)
    pd.testing.assert_series_equal(summary.modeled_5kg_date,old_summary.modeled_5kg_date)
    assert (summary.final_fish_count < old_summary.final_fish_count).all()
    np.testing.assert_allclose(summary.final_fish_count+summary.cumulative_baseline_deaths+summary.cumulative_treatment_deaths,690000)
    assert summary.treatment_mortality_unresolved_event_count.sum() > 0
