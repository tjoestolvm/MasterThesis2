from dataclasses import replace
import math
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_simulation, detect_cycles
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
    ('badebehandling', 'Azamethiphos | Hydrogenperoksid', 1, ['unresolved']),
    ('badebehandling | badebehandling', 'Hydrogenperoksid | Deltamethrin', 2, ['unresolved','unresolved']),
    ('fôrbehandling | badebehandling', 'Emamectin benzoat | Deltamethrin', 2, ['feed','unresolved']),
    ('badebehandling', 'Annet virkestoff', 1, ['unresolved']),
    ('badebehandling', '', 1, ['unresolved']),
    ('annen behandling', '', 1, ['nonmedicinal_average']),
    ('', '', 1, ['unresolved']),
])
def test_product_mapping_does_not_assume_positional_alignment(methods, products, count, categories):
    e = events(methods, products, count=count)
    assert [x['mortality_category'] for x in e] == categories
    assert all(x['mortality_unresolved_reason'] for x in e if x['mortality_category']=='unresolved')


@pytest.mark.parametrize('changes', [
    {'mortality_daily_thermal': -1}, {'mortality_daily_thermal': float('nan')},
    {'mortality_daily_medicinal': float('inf')}, {'treatment_mortality_days': 0},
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
    no_mortality = run_simulation(data, replace(cfg, mortality_daily_thermal=0))
    np.testing.assert_array_equal(result.weight_end_g, no_mortality.weight_end_g)
    assert result.feed_kg.iloc[0] == no_mortality.feed_kg.iloc[0]
    assert (result.feed_kg.iloc[1:] < no_mortality.feed_kg.iloc[1:]).all()


def test_pre_mortality_diagnostic_does_not_change_stopping_policy():
    cfg = replace(ModelConfig(), initial_fish=100, initial_weight_g=1000, site_mab_kg=106.5, stocked_cages=4,
                  max_density_kg_m3=106.5/(4*60806), fasting_days_thermal=0)
    data = pd.DataFrame(dict(date=[pd.Timestamp('2020-01-06')], temperature_celsius=[10],
        intervention_count=[1], intervention_methods=['termisk'], intervention_notes=['hele lokaliteten']))
    row = run_simulation(data,cfg).iloc[0]
    assert not row.pre_mortality_mab_ok and row.mab_ok
    assert not row.pre_mortality_density_ok and row.density_ok


def test_historical_growth_unchanged_and_death_balance():
    root = Path(__file__).resolve().parents[1]
    data = load_site_data(root/'tests/fixtures/naveide/naveide_timeseries.csv',11611)
    no_mortality = replace(ModelConfig(), **{f'mortality_daily_{m}': 0 for m in
                           ('thermal', 'mechanical', 'hydrogen_peroxide', 'freshwater', 'medicinal',
                            'nonmedicinal_average')})
    unresolved = 0
    for c in detect_cycles(data).query('complete_cycle').itertuples():
        active = data.loc[data.date.between(c.cycle_start, c.cycle_last_active_week)]
        result = run_simulation(active, ModelConfig(), stop_at_harvest=False, stop_at_constraint=False)
        control = run_simulation(active, no_mortality, stop_at_harvest=False, stop_at_constraint=False)
        np.testing.assert_array_equal(result.weight_end_g, control.weight_end_g)
        assert result.fish_end.iloc[-1] < control.fish_end.iloc[-1]
        assert result.fish_end.iloc[-1] + result.baseline_deaths.sum() + result.treatment_deaths.sum() == pytest.approx(ModelConfig().initial_fish)
        unresolved += result.treatment_mortality_unresolved_event_count.sum()
    assert unresolved > 0
