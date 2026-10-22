import numpy as np
import pandas as pd
import pytest

from economics.skeleton import FACTORS, GROUPS
from optimisation import partial_budget
from optimisation.cost_uncertainty import annuity_factor
from optimisation.policy_grid import eav, optima

R = 0.07


def settings(h=0.2, draws=4000, **kw):
    return dict(baseline="open", distribution="triangular", sensitivity_distribution="uniform",
                draws=draws, seed=7, ranges={f: h for f in FACTORS}, **kw)


def grid():
    rng = np.random.default_rng(1)
    rows = []
    for sid, weeks, kg in (("open", 70, 2.0e6), ("closed", 62, 2.2e6), ("other", 66, 2.1e6)):
        for j, h in enumerate((4.0, 5.0)):
            row = dict(key=f"{sid}|0|{h:g}", strategy=sid, transfer_g=None, harvest_kg=h, admissible=True,
                       pv_gutted_kg=kg * (1 + .1 * j), cycle_weeks=weeks + 3 * j, production_weeks=weeks - 10 + 3 * j,
                       gutted_kg=kg * 1.1)
            row.update({f"pvg_{g}": float(rng.uniform(1e6, 2e7)) for g in GROUPS})
            rows.append(row)
    g = pd.DataFrame(rows)
    g["pv_cost_nok"] = g[[f"pvg_{x}" for x in GROUPS]].sum(axis=1)
    return g


def test_items_add_up_to_the_eav_difference():
    g = grid()
    prices = [100, 120]
    opt = optima(g, prices, R)
    out = partial_budget.run(g, prices, R, settings(), opt)
    for p in prices:
        for sid, s in out["summary"][str(p)].items():
            rows = g.set_index("key")
            exact = eav(rows.loc[s["rule"]].to_dict(), p, R) - eav(rows.loc[s["baseline"]["rule"]].to_dict(), p, R)
            assert s["base"] == pytest.approx(exact, abs=1e-3)
            assert s["revenue"] + sum(i["base"] for i in s["items"].values()) == pytest.approx(s["base"], abs=1e-2)


def test_without_uncertainty_the_draws_equal_the_base_value():
    g = grid()
    out = partial_budget.run(g, [110], R, settings(h=0.0, draws=50), optima(g, [110], R))
    for s in out["summary"]["110"].values():
        assert s["deav"]["p5"] == pytest.approx(s["base"], abs=1e-3) == pytest.approx(s["deav"]["p95"], abs=1e-3)
        assert s["p_better"] in (0.0, 1.0)


def test_baseline_is_not_compared_with_itself_and_breakeven_gives_zero():
    g = grid()
    out = partial_budget.run(g, [110], R, settings(), optima(g, [110], R))
    s = out["summary"]["110"]
    assert "open" not in s and set(s) == {"closed", "other"}
    rows = g.set_index("key")
    c = s["closed"]
    i, i0 = rows.loc[c["rule"]], rows.loc[c["baseline"]["rule"]]
    a, a0 = annuity_factor(R, i.cycle_weeks) / 1e6, annuity_factor(R, i0.cycle_weeks) / 1e6
    f, m = "capex_semi_closed", c["breakeven"]["capex_semi_closed"]
    groups = [x for x in GROUPS if f in GROUPS[x][1]]
    diff = {x: i[f"pvg_{x}"] * a - i0[f"pvg_{x}"] * a0 for x in GROUPS}
    at_breakeven = 110 * (i.pv_gutted_kg * a - i0.pv_gutted_kg * a0) - sum(
        diff[x] * (m if x in groups else 1.0) for x in GROUPS)
    assert at_breakeven == pytest.approx(0.0, abs=1e-3)  # break-even is stored with four decimals


def test_draws_stay_within_bounds_and_are_centred():
    s = settings(h=0.5, draws=20000)
    tri, uni = partial_budget.draw_factors(s, "triangular"), partial_budget.draw_factors(s, "uniform")
    for m in (tri, uni):
        assert m.min() >= 0.5 and m.max() <= 1.5
        assert m.mean() == pytest.approx(1.0, abs=0.01)
    # Same uniform numbers: the triangular spread is smaller (sd h/sqrt(6) against h/sqrt(3)).
    assert tri.std() == pytest.approx(0.5 / np.sqrt(6), rel=0.03)
    assert uni.std() == pytest.approx(0.5 / np.sqrt(3), rel=0.03)


@pytest.mark.parametrize("change", [dict(h=1.0), dict(h=-0.1)])
def test_invalid_ranges_are_rejected(change):
    with pytest.raises(ValueError):
        partial_budget.check_settings(settings(**change))


def test_missing_factor_and_unknown_distribution_are_rejected():
    s = settings()
    del s["ranges"]["feed"]
    with pytest.raises(ValueError):
        partial_budget.check_settings(s)
    with pytest.raises(ValueError):
        partial_budget.check_settings(settings() | dict(distribution="normal"))
