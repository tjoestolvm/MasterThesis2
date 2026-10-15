"""The economic skeleton rebuilds the full ledger exactly, also for another discount rate,
economic lives, investments and cost multipliers (synthetic test values)."""
from dataclasses import replace

import pytest

from economics.cashflows import CATEGORIES, evaluate, ledger
from economics.skeleton import FACTORS, GROUPS, basis, build, by_category, price
from test_economics import rows, write_params

PLANTS = {
    "open": ([("conventional", 2)], None),
    "submerged": ([("submerged", 2)], None),
    "semi_closed": ([("semi_closed", 1)], None),
    "staged": ([("semi_closed", 1), ("conventional", 2)], ["nursery"] * 4 + ["growout"] * 6),
}


def setup(tmp_path, kind, r):
    params = write_params(tmp_path, r=r)
    plant, stage = PLANTS[kind]
    data = rows(treated_cages=1.5)
    if stage:
        data = data.assign(stage=stage)
    return params, plant, data


def changed(params, **values):
    return {**params, **{k: replace(params[k], value=v) for k, v in values.items()}}


def check(book, result, params):
    ev = evaluate(book, params)
    pv, total = by_category(result["pv"]), by_category(result["total"])
    for c in CATEGORIES:
        assert pv.get(c, 0.0) == pytest.approx(ev[f"pv_{c}"], rel=1e-9, abs=1e-3), c
        assert total.get(c, 0.0) == pytest.approx(book[c].sum(), rel=1e-9, abs=1e-3), c
    assert result["pv_gutted_kg"] == pytest.approx(ev["pv_gutted_kg"])
    assert result["cycle_weeks"] == ev["cycle_weeks"]


@pytest.mark.parametrize("kind", PLANTS)
@pytest.mark.parametrize("r", [0.0, .07])
def test_skeleton_reproduces_the_ledger(tmp_path, kind, r):
    params, plant, data = setup(tmp_path, kind, r)
    skel = build(data, plant, params, fallow_weeks=3, protected_t=100.0)
    check(ledger(data, plant, params, 3, protected_t=100.0), price(skel, basis(params)), params)


@pytest.mark.parametrize("kind", PLANTS)
def test_skeleton_follows_discount_rate_lives_and_investments(tmp_path, kind):
    params, plant, data = setup(tmp_path, kind, .07)
    skel = build(data, plant, params, fallow_weeks=3)
    other = changed(params, **{"discount_rate_real_annual": .04, "semi_closed.per_cage.cage.economic_life_years": 25,
                               "conventional.per_cage.net.economic_life_years": 5,
                               "conventional.per_cage.ring.investment_nok": 3_000_000,
                               "site.feed_barge.economic_life_years": 20})
    check(ledger(data, plant, other, 3), price(skel, basis(other)), other)


def test_multipliers_scale_unit_costs_and_maintenance_follows_capex(tmp_path):
    params, plant, data = setup(tmp_path, "staged", .07)
    skel = build(data, plant, params, fallow_weeks=3)
    m = dict(feed=1.5, capex_semi_closed=1.2, maintenance_energy=.5, transfer=.5)
    other = changed(params, **{"feed_price_nok_per_kg": 15 * 1.5, "semi_closed.per_cage.cage.investment_nok": 72_000_000,
                               "semi_closed.maintenance_share_of_investment_per_year": .05 * .5,
                               "conventional.maintenance_share_of_investment_per_year": .05 * .5,
                               "site_maintenance_share_of_investment_per_year": .05 * .5,
                               "electricity_price_nok_per_kwh": .5, "transfer_cost_nok_per_transfer": 50_000})
    check(ledger(data, plant, other, 3), price(skel, basis(params), m), other)


def test_every_group_has_known_factors():
    assert {f for _, fs in GROUPS.values() for f in fs} == set(FACTORS)
    assert {c for c, _ in GROUPS.values()} == set(CATEGORIES)
