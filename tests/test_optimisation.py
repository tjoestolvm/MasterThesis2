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
