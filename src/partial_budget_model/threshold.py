"""Break-even lice burden and the site conditions it corresponds to.

Across the borrowed cycles of one case, dLCOP (strategy - open, NOK/kg gutted) is fitted
by least squares against the lice burden of open net pens: the borrowed cycle's weeks with
a reported treatment per year with fish, the outcome of the empirical analysis (Chapter 5).
The break-even burden is where the line crosses zero. Its interval comes from resampling
the borrowed cycles; the cycles are not fully independent (same sites and years), so the
interval is a lower bound on the uncertainty.

The empirical model gives the expected burden at a site with median characteristics and its
rate ratio per unit of one characteristic, so the characteristic at which the expected burden
equals the break-even burden is median + ln(burden / burden at median) / ln(rate ratio).
"""
import math

import numpy as np


def line(x, y):
    """Least-squares intercept and slope."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    slope, intercept = np.polyfit(x, y, 1)
    return float(intercept), float(slope)


def break_even(x, y, draws=2000, seed=0, interval=(0.05, 0.95)):
    """Break-even burden where the fitted dLCOP is zero.

    Returns intercept, slope, burden (None when dLCOP does not fall with the burden),
    the interval of the burden over bootstrap draws, the share of draws with a falling line,
    and the observed burden range. A burden outside the range is an extrapolation."""
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None and math.isfinite(a) and math.isfinite(b)]
    if len(pairs) < 5:
        return None
    x, y = map(np.array, zip(*pairs))
    a, b = line(x, y)
    rng = np.random.default_rng(seed)
    found = []
    for _ in range(draws):
        i = rng.integers(0, len(x), len(x))
        if np.ptp(x[i]) == 0:
            continue
        ai, bi = line(x[i], y[i])
        if bi < 0:
            found.append(-ai / bi)
    lo, hi = (np.quantile(found, interval).tolist() if found else (None, None))
    return dict(intercept=a, slope=b, burden=-a / b if b < 0 else None, lo=lo, hi=hi,
                falling_share=len(found) / draws, n=int(len(x)),
                x_min=float(x.min()), x_max=float(x.max()))


def characteristic(burden, model, name):
    """Value of one site characteristic at which the expected burden equals `burden`, the
    others at their median (Chapter 5, Table 5.4)."""
    if burden is None or burden <= 0:
        return None
    c = model["characteristics"][name]
    return c["median"] + math.log(burden / model["burden_at_median"]) / math.log(c["rate_ratio"])


def expected_burden(value, model, name):
    c = model["characteristics"][name]
    return model["burden_at_median"] * c["rate_ratio"] ** (value - c["median"])
