"""Skretting 2012 table reproduced by Havbrukslare (NMBU).

Rates are interpreted as daily percentage weight increments. Linear interpolation
and optional boundary holding are our explicit implementation assumptions.
"""
from functools import lru_cache
from pathlib import Path
import math
import numpy as np


@lru_cache(maxsize=8)
def load_growth_table(path):
    """Load and validate a complete weight-by-temperature grid."""
    resolved=Path(path)
    if not resolved.is_absolute():
        resolved=Path(__file__).resolve().parents[2]/resolved
    a=np.genfromtxt(resolved,delimiter=',',names=True)
    expected=['weight_g',*[f'sgr_{t}c_percent_day' for t in range(1,21)],'reference_fcr_not_used','cumulative_reference_fcr_not_used']
    if list(a.dtype.names)!=expected or a.ndim!=1 or len(a)<2:
        raise ValueError('Invalid growth table schema')
    weights=a['weight_g']
    rates=np.column_stack([a[n] for n in expected[1:-2]])
    if not np.isfinite(weights).all() or not np.isfinite(rates).all() or (rates<0).any() or (np.diff(weights)<=0).any():
        raise ValueError('Growth table must have finite increasing weights and nonnegative rates')
    weights.setflags(write=False);rates.setflags(write=False)
    return weights,np.arange(1.,21.),rates


def daily_growth_percent(weight_g, temperature_c, cfg):
    """Bilinearly interpolate; never silently extrapolate beyond the table."""
    weights,temps,rates=load_growth_table(cfg.growth_table_path)
    if not math.isfinite(weight_g) or weight_g<=0 or not math.isfinite(temperature_c):
        raise ValueError('Growth lookup requires positive finite weight and finite temperature')
    outside=weight_g<weights[0] or weight_g>weights[-1] or temperature_c<temps[0] or temperature_c>temps[-1]
    if cfg.growth_table_boundary_policy not in ('error','clamp'):
        raise ValueError('Unknown growth table boundary policy')
    if outside and cfg.growth_table_boundary_policy=='error':
        raise ValueError(f'Outside growth table: {weight_g:g} g, {temperature_c:g} C')
    wi=int(np.clip(np.searchsorted(weights,weight_g,side='right')-1,0,len(weights)-2))
    fraction=np.clip((weight_g-weights[wi])/(weights[wi+1]-weights[wi]),0.,1.)
    curve=rates[wi]*(1-fraction)+rates[wi+1]*fraction
    return float(np.interp(temperature_c,temps,curve))


def weekly_table_growth(weight_g, temperature_c, cfg):
    """Seven daily updates at the supplied weekly temperature, plus boundary audit."""
    weights,temps,_=load_growth_table(cfg.growth_table_path)
    w=float(weight_g)
    weight_outside=False
    for _ in range(7):
        weight_outside |= w<weights[0] or w>weights[-1]
        w *= 1+daily_growth_percent(w,temperature_c,cfg)/100
    return w-weight_g, dict(
        growth_temperature_outside_table=temperature_c<temps[0] or temperature_c>temps[-1],
        growth_weight_outside_table=bool(weight_outside),
        temperature_effective_c=float(np.clip(temperature_c,temps[0],temps[-1])))
