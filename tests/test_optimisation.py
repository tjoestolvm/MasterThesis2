"""EAV optimisation over the weight-rule grid: selection logic on synthetic rules."""
import math

import pandas as pd
import pytest

from economics.metrics import equivalent_annual
from optimisation.policy_grid import eav, key, optima


def point(sid, t, h, pv_kg, pv_cost, weeks, admissible=True):
    return dict(key=key(sid, t, h), strategy=sid, transfer_g=t, harvest_kg=h, admissible=admissible,
                pv_gutted_kg=pv_kg, pv_cost_nok=pv_cost, cycle_weeks=weeks)


def test_key_format():
    assert key("semi_closed_to_open", 1000, 5.0) == "semi_closed_to_open|1000|5"
    assert key("conventional_matched", None, 4.25) == "conventional_matched|0|4.25"


def test_eav_matches_annuity_and_excludes_inadmissible_rules():
    p = point("a", None, 5.0, 2_000_000, 150e6, 76)
    assert eav(p, 100, .07) == pytest.approx(equivalent_annual(100 * 2e6 - 150e6, .07, 76) / 1e6)
    assert eav({**p, "admissible": False}, 100, .07) == -math.inf


def test_optimum_depends_on_price_and_never_picks_inadmissible_rules():
    # Heavier fish: more kg but a longer cycle and higher cost.
    grid = pd.DataFrame([point("a", None, 4.0, 1_800_000, 120e6, 60),
                         point("a", None, 5.0, 2_500_000, 175e6, 76),
                         point("a", None, 5.5, 9_000_000, 1e6, 80, admissible=False),
                         point("b", None, 5.0, 0, 0, 70, admissible=False)])
    best = optima(grid, [70, 140], .07)
    assert best["a"]["70"] == "a|0|4" and best["a"]["140"] == "a|0|5"
    assert best["b"]["70"] is None


# ---------------------------------------------------------------------------
# Cost uncertainty: multipliers per cost category.
import numpy as np

from economics.skeleton import FACTORS, GROUPS
from optimisation.cost_uncertainty import check_settings, draw_multipliers, run as run_draws
from optimisation.policy_grid import pv_cost

MC = dict(low=.5, high=1.5, distribution="uniform", draws=4000, seed=1)


def costed(sid, h, pv_kg, feed, other, weeks, admissible=True, maintenance=0.0):
    pv = {f"pvg_{g}": 0.0 for g in GROUPS} | {"pvg_feed": feed, "pvg_labour": other,
                                              "pvg_maintenance_semi_closed": maintenance}
    return point(sid, None, h, pv_kg, feed + other + maintenance, weeks, admissible) | pv


def test_cost_multipliers_scale_each_category():
    p = costed("a", 5.0, 2e6, 100e6, 50e6, 76)
    assert pv_cost(p) == 150e6
    assert pv_cost(p, {"feed": 1.5, "labour": .5}) == pytest.approx(175e6)
    assert eav(p, 100, .07, {"feed": 1.5}) < eav(p, 100, .07)
    # Maintenance is a share of investment: it scales with capex and with maintenance-and-energy.
    q = costed("a", 5.0, 2e6, 0, 0, 76, maintenance=10e6)
    assert pv_cost(q, {"capex_semi_closed": 1.5, "maintenance_energy": .5}) == pytest.approx(7.5e6)
    assert pv_cost(q, {"capex_conventional": 1.5}) == pytest.approx(10e6)


@pytest.mark.parametrize("bad", [dict(low=-.1), dict(low=1.1), dict(high=.9), dict(distribution="normal"), dict(draws=0)])
def test_settings_that_allow_impossible_costs_are_rejected(bad):
    with pytest.raises(ValueError):
        check_settings(MC | bad)


@pytest.mark.parametrize("distribution", ["uniform", "triangular"])
def test_multipliers_stay_within_bounds_and_are_never_negative(distribution):
    m = draw_multipliers(MC | dict(distribution=distribution))
    assert m.shape == (4000, len(FACTORS))
    assert m.min() >= .5 and m.max() <= 1.5 and abs(m.mean() - 1) < .02


def test_monte_carlo_without_uncertainty_reproduces_the_base_optimum():
    grid = pd.DataFrame([costed("a", 4.0, 1.8e6, 80e6, 40e6, 60), costed("a", 5.0, 2.5e6, 115e6, 60e6, 76),
                         costed("b", 5.0, 2.0e6, 90e6, 60e6, 70), costed("b", 5.5, 9e6, 1e6, 0, 80, admissible=False)])
    base = optima(grid, [100], .07)
    out, m, draws = run_draws(grid, [100], .07, MC | dict(low=1, high=1, draws=10), base)
    s = out["summary"]["100"]
    for sid in "ab":
        expected = eav(grid.set_index("key").loc[base[sid]["100"]].to_dict() | {"admissible": True}, 100, .07)
        assert s[sid]["fixed"]["p50"] == pytest.approx(expected, abs=1e-3)
        assert s[sid]["reoptimised"]["p5"] == pytest.approx(expected, abs=1e-3)
        assert s[sid]["p_base_rule_optimal"] == 1
    assert s["a"]["p_best_strategy"] + s["b"]["p_best_strategy"] == pytest.approx(1)


def test_reoptimised_eav_is_never_below_the_fixed_rule():
    grid = pd.DataFrame([costed("a", 4.0, 1.8e6, 80e6, 40e6, 60), costed("a", 5.0, 2.5e6, 115e6, 60e6, 76)])
    out, m, draws = run_draws(grid, [70, 100], .07, MC, optima(grid, [70, 100], .07))
    for p in ("70", "100"):
        d = draws[p]["a"]
        assert (d["reoptimised"] >= d["fixed"] - 1e-9).all()
        assert 0 <= out["summary"][p]["a"]["p_loss_fixed"] <= 1
