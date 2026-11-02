"""Partial budget of a strategy against open net pens for one borrowed cycle.

Main measure: the levelised cost of production, LCOP = PV of all costs over the cycle
(stocking to the end of fallow) / PV of kg gutted, in NOK per kg gutted. dLCOP = LCOP of the
strategy - LCOP of open net pens; negative means the strategy is cheaper per kg. It splits
exactly into cost categories (PV of the category / PV of kg gutted). EAV at fixed salmon
prices is kept as a check. Costs are rebuilt from each outcome's economic skeleton, so the
discount rate, unit costs, licence price and investments can be changed without simulating
again.

Break-even investment: the strategy's LCOP is linear in the investment of one component
(its annuity and its maintenance share both scale with it, the kilos do not). The break-even
is the investment at which dLCOP is zero, holding everything else at its value.
"""
import copy

from economics import skeleton
from economics.metrics import equivalent_annual

CATEGORY_ORDER = ["feed", "smolts", "treatments", "harvest", "other_operating", "labour",
                  "infrastructure_capital", "infrastructure_operation", "licence", "transfer"]


def basis_for(base, variant, mtb_price):
    """Pricing basis for a variant: discount rate and licence price (NOK per tonne MTB)."""
    b = dict(base)
    if variant.get("rate") is not None:
        b["r"] = float(variant["rate"])
    b["mtb_price"] = float(variant.get("mtb_price", mtb_price))
    return b


def lcop(skel, b, multipliers):
    """LCOP (NOK/kg gutted), per category, and the priced skeleton."""
    pr = skeleton.price(skel, b, multipliers)
    kg = pr["pv_gutted_kg"]
    cats = skeleton.by_category(pr["pv"])
    return pr["pv_cost"] / kg, {c: cats.get(c, 0.0) / kg for c in CATEGORY_ORDER}, pr


def eav(pr, b, price):
    """EAV (MNOK/year) of a priced skeleton at a salmon price."""
    return equivalent_annual(price * pr["pv_gutted_kg"] - pr["pv_cost"], b["r"], pr["cycle_weeks"]) / 1e6


def with_investment(b, item, extra_nok):
    b2 = dict(b)
    b2["items"] = copy.deepcopy(b["items"])
    b2["items"][item]["investment"] += extra_nok
    return b2


def break_even(skel_s, b, multipliers, item, d_lcop):
    """Investment (MNOK) in `item` at which the strategy's LCOP equals open net pens', or None
    when the strategy does not use the item. Negative: not cheaper even if free."""
    l0 = lcop(skel_s, b, multipliers)[0]
    l1 = lcop(skel_s, with_investment(b, item, 1e6), multipliers)[0]
    slope = l1 - l0                      # NOK/kg per MNOK invested (positive)
    if abs(slope) < 1e-12:
        return None
    return b["items"][item]["investment"] / 1e6 - d_lcop / slope


def compare(out_s, out_o, b, multipliers, items_for_break_even, eav_prices=()):
    """dLCOP, items, break-even investments and dEAV at `eav_prices` against open, or None."""
    if not (out_s.get("admissible") and out_o.get("admissible")):
        return None
    l_s, c_s, p_s = lcop(out_s["skel"], b, multipliers)
    l_o, c_o, p_o = lcop(out_o["skel"], b, multipliers)
    d = l_s - l_o
    items = {c: c_s[c] - c_o[c] for c in CATEGORY_ORDER}
    be = {k: break_even(out_s["skel"], b, multipliers, item, d) for k, item in items_for_break_even.items()}
    d_eav = {str(p): eav(p_s, b, p) - eav(p_o, b, p) for p in eav_prices}
    return dict(d_lcop=d, lcop=l_s, lcop_open=l_o, items=items, break_even=be, d_eav=d_eav)
