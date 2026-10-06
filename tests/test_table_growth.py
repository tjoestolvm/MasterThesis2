"""Numerical table lookup, units, treatment mapping and boundary regressions."""
from dataclasses import replace
import math
import pytest
import numpy as np
from aquaculture_model.config import ModelConfig
from aquaculture_model.growth import weekly_growth_g
from aquaculture_model.table_growth import load_growth_table, daily_growth_percent, weekly_table_growth


def config(**changes):
    return replace(ModelConfig(),growth_engine='skretting_table',**changes)


def test_source_grid_and_exact_cells():
    c=config()
    weights,temps,rates=load_growth_table(c.growth_table_path)
    assert rates.shape==(34,20)
    assert daily_growth_percent(150,10,c)==pytest.approx(1.715)
    assert daily_growth_percent(1000,13,c)==1.14
    assert daily_growth_percent(5250,20,c)==.36
    assert daily_growth_percent(100,20,c)<daily_growth_percent(100,16,c)


def test_linear_interpolation_in_both_dimensions():
    c=config()
    assert daily_growth_percent(175,10.5,c)==pytest.approx((.25*(1.79+1.95)+.75*(1.64+1.77))/2)


def test_daily_percentage_compounding_units_and_weight_updates():
    c=config()
    w=150.
    for _ in range(7):
        # At 10 C the first weight segment is exactly linear from 100 to 200 g.
        r=1.79+(w-100)/100*(1.64-1.79)
        w*=1+r/100
    gain,audit=weekly_table_growth(150,10,c)
    assert gain==pytest.approx(w-150)
    assert gain!=pytest.approx(150*math.expm1(7*1.71/100))
    assert not audit['growth_weight_outside_table']


def test_table_recovery_preserves_relative_tgc_loss_and_fasting():
    from aquaculture_model.growth import tgc_weight_next
    new=config()
    args=dict(post_coverage=.4,post_delta_tgc=-.415,coverage=.5,fasting_days=4,additional_fasting_days=3)
    reference=tgc_weight_next(1000,12,2.5,14)-1000
    recovery=tgc_weight_next(1000,12,2.5-.415,14)-1000
    expected=(.6+.4*recovery/reference)*(.5*4/7+.5*3/7)
    new_p,new_a=weekly_growth_g(1000,12,new,**args)
    assert new_a/new_p==pytest.approx(expected)
    assert weekly_growth_g(1000,12,new,additional_fasting_days=7)[1]==0


def test_boundary_policy_is_explicit_and_audited():
    with pytest.raises(ValueError,match='Outside growth table'):
        weekly_table_growth(150,20.6,config(growth_table_boundary_policy='error'))
    c=config(growth_table_boundary_policy='clamp')
    gain,audit=weekly_table_growth(150,20.6,c)
    assert gain==weekly_table_growth(150,20,c)[0]
    assert audit['growth_temperature_outside_table']
    assert audit['temperature_effective_c']==20
    _,audit=weekly_table_growth(5249,13,c)
    assert audit['growth_weight_outside_table']
    with pytest.raises(ValueError,match='Outside growth table'):
        weekly_table_growth(5249,13,config(growth_table_boundary_policy='error'))
    with pytest.raises(ValueError,match='finite'):
        daily_growth_percent(150,np.nan,c)


def test_unknown_engine_rejected():
    with pytest.raises(ValueError,match='Unknown growth_engine'):
        weekly_growth_g(150,10,replace(ModelConfig(),growth_engine='typo'))
