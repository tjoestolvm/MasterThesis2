"""Skretting weight-by-temperature growth table and its weight-dependent FCR.

kombo 2 uses Skretting (2018) as reproduced in Føsund & Strandkleiv (2021), Appendix B
(data/growth/skretting_fosund2021_sgr.csv): 100-5500 g, 5-15 C, with an FCR column.
The earlier Havbrukslare Skretting 2012 table (1-20 C, no active FCR) still loads.

Rates are interpreted as daily percentage weight increments. Bilinear interpolation
and optional boundary holding are our explicit implementation assumptions.
"""
from functools import lru_cache
from pathlib import Path
import math
import re
import numpy as np

SGR_COLUMN = re.compile(r"sgr_(\d+)c_percent_day")


@lru_cache(maxsize=8)
def load_growth_table(path):
    """Load and validate a complete weight-by-temperature grid.

    Returns (weights, temperatures, rates, fcr); fcr is None when the table has no
    active FCR column (the 2012 table marks its FCR columns '_not_used').
    """
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = Path(__file__).resolve().parents[2] / resolved
    a = np.genfromtxt(resolved, delimiter=',', names=True)
    names = list(a.dtype.names)
    sgr = [n for n in names if SGR_COLUMN.fullmatch(n)]
    temps = np.array([float(SGR_COLUMN.fullmatch(n).group(1)) for n in sgr])
    if names[0] != 'weight_g' or len(sgr) < 2 or a.ndim != 1 or len(a) < 2 or (np.diff(temps) <= 0).any():
        raise ValueError('Invalid growth table schema')
    weights = a['weight_g']
    rates = np.column_stack([a[n] for n in sgr])
    if not np.isfinite(weights).all() or not np.isfinite(rates).all() or (rates < 0).any() or (np.diff(weights) <= 0).any():
        raise ValueError('Growth table must have finite increasing weights and nonnegative rates')
    fcr = a['fcr'] if 'fcr' in names else None
    if fcr is not None and (not np.isfinite(fcr).all() or (fcr <= 0).any()):
        raise ValueError('Growth table FCR values must be positive and finite')
    for array in (weights, rates, temps, *([] if fcr is None else [fcr])):
        array.setflags(write=False)
    return weights, temps, rates, fcr


def daily_growth_percent(weight_g, temperature_c, cfg):
    """Bilinearly interpolate; never silently extrapolate beyond the table."""
    weights, temps, rates, _ = load_growth_table(cfg.growth_table_path)
    if not math.isfinite(weight_g) or weight_g <= 0 or not math.isfinite(temperature_c):
        raise ValueError('Growth lookup requires positive finite weight and finite temperature')
    outside = weight_g < weights[0] or weight_g > weights[-1] or temperature_c < temps[0] or temperature_c > temps[-1]
    if cfg.growth_table_boundary_policy not in ('error', 'clamp'):
        raise ValueError('Unknown growth table boundary policy')
    if outside and cfg.growth_table_boundary_policy == 'error':
        raise ValueError(f'Outside growth table: {weight_g:g} g, {temperature_c:g} C')
    wi = int(np.clip(np.searchsorted(weights, weight_g, side='right') - 1, 0, len(weights) - 2))
    fraction = np.clip((weight_g - weights[wi]) / (weights[wi + 1] - weights[wi]), 0., 1.)
    curve = rates[wi] * (1 - fraction) + rates[wi + 1] * fraction
    return float(np.interp(temperature_c, temps, curve))


def weekly_table_growth(weight_g, temperature_c, cfg, rate_factor=1.0):
    """Seven daily updates at the supplied weekly temperature, plus boundary audit.

    rate_factor scales the daily rate (post-treatment growth loss, growth.recovery_rate_factor).
    """
    weights, temps, _, _ = load_growth_table(cfg.growth_table_path)
    w = float(weight_g)
    weight_outside = False
    for _ in range(7):
        weight_outside |= w < weights[0] or w > weights[-1]
        w *= 1 + rate_factor * daily_growth_percent(w, temperature_c, cfg) / 100
    return w - weight_g, dict(
        growth_temperature_outside_table=temperature_c < temps[0] or temperature_c > temps[-1],
        growth_weight_outside_table=bool(weight_outside),
        temperature_effective_c=float(np.clip(temperature_c, temps[0], temps[-1])))


def fcr_at(weight_g, cfg):
    """Feed per kg biomass gain for fish of this weight.

    'table': the table's FCR column, linear in weight, boundary values held outside
    its support. 'constant': cfg.fcr. Works elementwise on arrays.
    """
    if cfg.fcr_source == 'constant':
        return np.full_like(np.asarray(weight_g, dtype=float), cfg.fcr) if np.ndim(weight_g) else float(cfg.fcr)
    if cfg.fcr_source != 'table':
        raise ValueError('Unknown fcr_source')
    weights, _, _, fcr = load_growth_table(cfg.growth_table_path)
    if fcr is None:
        raise ValueError('fcr_source="table" requires a growth table with an fcr column')
    value = np.interp(weight_g, weights, fcr)
    return float(value) if np.ndim(value) == 0 else value
