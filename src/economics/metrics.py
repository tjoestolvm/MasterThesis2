"""Discounting, annuities and the two comparison metrics (LCOP and EAV).

Time is measured in weeks from stocking. A real annual discount rate r gives the
weekly rate r_w = (1+r)^(1/52) - 1.
"""
import math


def weekly_rate(r):
    return (1.0 + r) ** (1.0 / 52.0) - 1.0


def discount(weeks, r):
    """Discount factor for a cash flow `weeks` after stocking."""
    return (1.0 + r) ** (-weeks / 52.0)


def annuity_factor(r, years):
    """Capital recovery factor: equal annual payment per unit of investment."""
    if years <= 0:
        raise ValueError("Economic life must be positive")
    return 1.0 / years if r == 0 else r / (1.0 - (1.0 + r) ** -years)


def weekly_from_annual(annual, r):
    """Weekly end-of-week payment with the same present value as `annual` paid at year end."""
    rw = weekly_rate(r)
    return annual / 52.0 if rw == 0 else annual * rw / ((1.0 + rw) ** 52 - 1.0)


def equivalent_annual(npv_cycle, r, cycle_weeks):
    """Annual payment over cycle_weeks with the same present value as one cycle's NPV.

    Equal to the infinite-horizon value of a repeating cycle, expressed per year,
    so strategies with different cycle lengths become comparable.
    """
    years = cycle_weeks / 52.0
    if not math.isfinite(npv_cycle):
        return float("nan")
    return npv_cycle / years if r == 0 else npv_cycle * r / (1.0 - (1.0 + r) ** -years)
