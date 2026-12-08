"""Economic layer: parameter rules, discounting, ledger accounting and metrics.

All numbers here are synthetic test values, not proposed parameters.
"""
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd
import pytest
from economics.parameters import load_parameters, value, Parameter
from economics.metrics import annuity_factor, weekly_from_annual, discount, equivalent_annual, weekly_rate
from economics.cashflows import ledger, evaluate, annual_plant_costs, annual_site_costs, annual_labour, CATEGORIES, PRICED_AS
from economics.sensitivity import (load_spec, expand_cases, apply_level, cases, case_parameters, costs, scaled, run_cycle,
                                   linear_switch, grid_switch)

ROOT = Path(__file__).resolve().parents[1]


def p(value, status="assumption"):
    return {"value": value, "unit": "test", "source": "synthetic test value", "status": status}


def write_params(tmp_path, *, r=0.0, prices=(80,)):
    shared = {"discount_rate_real_annual": p(r), "price_scenarios_nok_per_kg_round": p(list(prices), "scenario"), "feed_price_nok_per_kg": p(15),
              "smolt_price_nok_per_fish": p(10), "harvest_cost_nok_per_kg_round": p(5),
              "insurance_nok_per_kg_round": p(.5), "other_operating_cost_nok_per_kg_round": p(2),
              "treatment_cost_nok_per_kg_treated": {"thermal": p(.4), "mechanical": p(.3), "hydrogen_peroxide": p(.5),
                                                    "freshwater": p(1.3), "medicinal": p(.4),
                                                    "nonmedicinal_average": p(.6), "national_average": p(.7)},
              "well_boat_cost_nok_per_kg_moved": p(1), "nursery_fallow_weeks": p(2),
              "labour_round_tonnes_per_fte": p(250), "live_per_round_weight": p(1.25), "site_cost_share_per_cohort": p(1),
              "labour_cost_nok_per_fte": p(1_040_000), "electricity_price_nok_per_kwh": p(1),
              "mtb_price_nok_per_tonne": p(200_000), "preventive_lice_cost_nok_per_kg_round": p(0)}
    def item(i, n): return {"investment_nok": p(i), "economic_life_years": p(n)}
    def opex(fte=0, kwh=0, closed=0): return {"maintenance_share_of_investment_per_year": p(.05),
                                              "uses_preventive_lice_measures": p(1 - closed),
                                              "energy_kwh_per_cage_year": p(kwh), "extra_fte_per_site": p(fte),
                                              "meets_closed_unit_conditions": p(closed)}
    tech = {"site": {"feed_barge": item(20_000_000, 10)}, "site_maintenance_share_of_investment_per_year": p(.05),
            "conventional": {"per_cage": {"ring": item(2_000_000, 8), "net": item(300_000, 3)}, **opex()},
            "submerged": {"per_cage": {"extra": item(1_000_000, 10)}, **opex()},
            "semi_closed": {"per_cage": {"cage": item(60_000_000, 15)}, **opex(fte=1, kwh=520_000, closed=1)}}
    (tmp_path / "shared.json").write_text(json.dumps(shared))
    (tmp_path / "tech.json").write_text(json.dumps(tech))
    return load_parameters(tmp_path / "shared.json", tmp_path / "tech.json")


def rows(weeks=10, harvest_kg=1_000_000.0, treated_kg=0.0, category="thermal"):
    df = pd.DataFrame(dict(week_index=range(weeks), smolts_stocked=0.0, feed_kg=1000.0, biomass_start_kg=520_000.0,
                           treated_biomass_kg=0.0, treatment_categories="", moved_biomass_kg=0.0,
                           harvested_live_biomass_kg=0.0))
    df.loc[0, "smolts_stocked"] = 100_000
    df.loc[weeks - 1, "harvested_live_biomass_kg"] = harvest_kg
    df.loc[2, "treated_biomass_kg"] = treated_kg
    df.loc[2, "treatment_categories"] = category if treated_kg else ""
    return df


# Output-based labour: 1,000 t live / 1.25 = 800 t round per cycle / 250 t per FTE x 1.04 MNOK (synthetic values).
OUTPUT_LABOUR = 800 / 250 * 1_040_000


def test_parameter_rules(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"x": {"value": None, "unit": "u", "source": "", "status": "missing"},
                                                 "_comment": "ignored", "g": {"y": p(1)}}))
    params = load_parameters(tmp_path / "a.json")
    assert params["x"].status == "missing" and "g.y" in params
    with pytest.raises(ValueError, match="missing"):
        value(params, "x")
    for bad in [{"x": {**p(1), "source": ""}}, {"x": p(-1)}, {"x": p(1, "guess")}, {"x": {"value": 1}}]:
        (tmp_path / "b.json").write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            load_parameters(tmp_path / "b.json")
    (tmp_path / "c.json").write_text(json.dumps({"g": {"y": p(2)}}))
    with pytest.raises(ValueError, match="Duplicate"):
        load_parameters(tmp_path / "a.json", tmp_path / "c.json")


def test_textbook_discounting():
    assert annuity_factor(.07, 10) == pytest.approx(0.142378, abs=1e-6)
    assert annuity_factor(0, 8) == pytest.approx(1 / 8)
    assert discount(52, .1) == pytest.approx(1 / 1.1)
    # 52 weekly payments have the same present value as one annual payment at year end.
    rw = weekly_rate(.08)
    weekly = weekly_from_annual(1000, .08)
    assert sum(weekly * (1 + rw) ** -k for k in range(1, 53)) == pytest.approx(1000 / 1.08)
    # A cycle NPV repeated forever equals its annual equivalent paid forever.
    npv, years = 1e6, 1.5
    perpetual_cycles = npv / (1 - 1.08 ** -years)
    assert equivalent_annual(npv, .08, years * 52) / .08 == pytest.approx(perpetual_cycles)


def test_ledger_accounting_without_discounting(tmp_path):
    params = write_params(tmp_path)
    book = ledger(rows(treated_kg=300_000), [("conventional", 2)], params, fallow_weeks=4)
    assert len(book) == 1 + 10 + 4 and book.time_weeks.iloc[-1] == 14
    assert book.feed.sum() == pytest.approx(10 * 1000 * 15)
    assert book.smolts.sum() == book.smolts.iloc[0] == pytest.approx(100_000 * 10)
    assert book.treatments.sum() == pytest.approx(300_000 * .4)
    mixed = ledger(rows(treated_kg=300_000, category="mechanical | freshwater"), [("conventional", 2)], params, 4)
    assert mixed.treatments.sum() == pytest.approx(300_000 * 1.3)  # costliest method of the week
    for category, price in [("unresolved", .4), ("feed", .4), ("nonmedicinal_average", .6), ("national_average", .7)]:
        # Unidentified baths and in-feed at the medicinal price; averages at their own price.
        book_c = ledger(rows(treated_kg=300_000, category=category), [("conventional", 2)], params, 4)
        assert book_c.treatments.sum() == pytest.approx(300_000 * price)
    assert book.round_kg.sum() == pytest.approx(800_000)
    assert book.harvest.sum() == pytest.approx(800_000 * 5)
    assert book.other_operating.sum() == pytest.approx(800_000 * 2.5)
    assert book.labour.sum() == pytest.approx(OUTPUT_LABOUR)
    assert book.well_boat.sum() == 0
    split = rows().assign(moved_biomass_kg=[0.0] * 5 + [260_000.0] + [0.0] * 4)
    assert ledger(split, [("conventional", 2)], params, 4).well_boat.sum() == pytest.approx(260_000)
    capital = 20_000_000 / 10 + 2 * (2_000_000 / 8 + 300_000 / 3)
    assert book.infrastructure_capital.sum() == pytest.approx(capital * 14 / 52)
    maintenance = .05 * (20_000_000 + 2 * 2_300_000)
    assert book.infrastructure_operation.sum() == pytest.approx(maintenance * 14 / 52)
    result = evaluate(book, params)
    total = sum(book[c].sum() for c in CATEGORIES)
    assert result["lcop_nok_per_kg_round"] == pytest.approx(total / 800_000)
    assert sum(result[f"lcop_{c}"] for c in CATEGORIES) == pytest.approx(result["lcop_nok_per_kg_round"])
    assert result["eav_mnok_per_year_at_80"] == pytest.approx((80 * 800_000 - total) * 52 / 14 / 1e6)
    assert result["round_t_per_year"] == pytest.approx(800 * 52 / 14)


def test_technology_specific_plant_costs(tmp_path):
    params = write_params(tmp_path)
    conv_capital, _, _ = annual_plant_costs([("conventional", 6)], params)
    sub_capital, _, _ = annual_plant_costs([("submerged", 6)], params)
    # Submerged = conventional components + its own extra investment.
    assert sub_capital - conv_capital == pytest.approx(6 * 1_000_000 / 10)
    _, maintenance, energy = annual_plant_costs([("semi_closed", 1)], params)
    maintenance += annual_site_costs(params)[1]
    assert maintenance == pytest.approx(.05 * 20_000_000 + .05 * 60_000_000)
    assert energy == pytest.approx(520_000 * 1)
    # Pumps run only while fish are in the sea: no energy in fallow weeks.
    book = ledger(rows(), [("semi_closed", 1)], params, fallow_weeks=4)
    fallow = book.phase.eq("fallow")
    assert book.loc[fallow, "infrastructure_operation"].sum() == pytest.approx(maintenance * 4 / 52)
    assert book.infrastructure_operation.sum() == pytest.approx(maintenance * 14 / 52 + energy * 10 / 52)
    # Extra staffing is counted once per distinct technology, as the unit's share of the site's extra staff.
    assert annual_labour([("semi_closed", 1), ("conventional", 6)], params) == pytest.approx(1_040_000)


def test_site_costs_are_shared_between_units(tmp_path):
    params = write_params(tmp_path)
    whole, whole_maint = annual_site_costs(params)
    params["site_cost_share_per_cohort"] = Parameter("site_cost_share_per_cohort", 1 / 3, "share", "test", "assumption")
    shared, shared_maint = annual_site_costs(params)
    assert whole - shared == pytest.approx(2 / 3 * 20_000_000 / 10)
    assert whole_maint - shared_maint == pytest.approx(2 / 3 * .05 * 20_000_000)
    assert annual_labour([("semi_closed", 1)], params) == pytest.approx(1_040_000 / 3)


def test_discounting_raises_cost_of_early_spending(tmp_path):
    flat = evaluate(ledger(rows(), [("conventional", 1)], write_params(tmp_path), 4), write_params(tmp_path))
    params = write_params(tmp_path, r=.1)
    discounted = evaluate(ledger(rows(), [("conventional", 1)], params, 4), params)
    assert discounted["lcop_smolts"] > flat["lcop_smolts"]


def test_unharvested_scenario_has_no_cost_per_kg(tmp_path):
    params = write_params(tmp_path)
    result = evaluate(ledger(rows(harvest_kg=0.0), [("conventional", 1)], params, 4), params)
    assert result["status"] == "not_harvested"
    assert math.isnan(result["lcop_nok_per_kg_round"]) and math.isnan(result["eav_mnok_per_year_at_80"])


def test_project_parameter_files_are_valid():
    root = ROOT / "config/economics"
    load_parameters(root / "shared.json", root / "technologies.json", root / "production_areas.json")  # raises if invalid


def _sensitivity_params(tmp_path, r=.05):
    params = write_params(tmp_path, r=r)
    params["fallow_weeks"] = Parameter("fallow_weeks", 4, "weeks", "test", "data")
    return params


SPEC = {"factors": [
    {"id": "rate", "label": "rate", "parameters": ["discount_rate_real_annual"], "reference": "discount_rate_real_annual",
     "low": {"label": "", "value": .02}, "high": {"label": "", "value": .1}, "switching": {"grid": [0, .3, .01]}},
    {"id": "sc", "label": "SC investment", "parameters": ["semi_closed.per_cage.*.investment_nok"],
     "reference": "semi_closed.per_cage.cage.investment_nok", "low": {"label": "", "multiplier": .5},
     "high": {"label": "", "value": 66_000_000, "set": {"semi_closed.maintenance_share_of_investment_per_year": .06}}},
    {"id": "treat", "label": "treatment price", "parameters": ["treatment_cost_nok_per_kg_treated.*"],
     "reference": "treatment_cost_nok_per_kg_treated.thermal", "high": {"label": "", "multiplier": 2}, "switching": "linear"},
    {"id": "sc_switch", "label": "SC investment", "parameters": ["semi_closed.per_cage.*.investment_nok"],
     "reference": "semi_closed.per_cage.cage.investment_nok", "switching": "linear"}],
    "cases": [{"id": "no_licence", "label": "no licence", "economic": {"set": {"discount_rate_real_annual": .03}}},
              {"id": "sc_case", "label": "sc", "economic": {"factor": "sc", "level": "low"}},
              {"id": "deep", "label": "deep", "biology": {"lice_exposure_power": 1.0}}]}


def test_sensitivity_factors_scale_groups_and_combine(tmp_path):
    params = _sensitivity_params(tmp_path)
    (tmp_path / "s.json").write_text(json.dumps(SPEC))
    spec = load_spec(tmp_path / "s.json")
    high = apply_level(params, spec["factors"][1], "high")
    assert high["semi_closed.per_cage.cage.investment_nok"].value == pytest.approx(66_000_000)
    assert high["semi_closed.maintenance_share_of_investment_per_year"].value == .06
    assert params["semi_closed.per_cage.cage.investment_nok"].value == 60_000_000  # the base is not changed
    treat = apply_level(params, spec["factors"][2], "high")
    assert all(treat[n].value == pytest.approx(2 * params[n].value) for n in params
               if n.startswith("treatment_cost_nok_per_kg_treated."))
    ids = [c for c, _ in cases(params, spec)]
    assert ids == ["base", "rate_low", "rate_high", "sc_low", "sc_high", "treat_high"]  # one level at a time
    by_id = {c["id"]: c for c in spec["cases"]}
    assert case_parameters(params, spec, by_id["no_licence"])["discount_rate_real_annual"].value == .03
    assert case_parameters(params, spec, by_id["sc_case"])["semi_closed.per_cage.cage.investment_nok"].value == 30_000_000
    assert case_parameters(params, spec, by_id["deep"]) is params and case_parameters(params, spec, None) is params
    two = {**SPEC, "cases": [{"id": "rule", "label": "Rule", "base": "0.5",
                              "low": {"label": "0.25", "biology": {"lice_exposure_power": .25}},
                              "high": {"label": "0.75", "biology": {"lice_exposure_power": .75}}}]}
    expanded = expand_cases(two)
    assert [(c["id"], c["label"], c["biology"]["lice_exposure_power"]) for c in expanded] == [
        ("rule_low", "Rule: 0.25", .25), ("rule_high", "Rule: 0.75", .75)]
    (tmp_path / "two.json").write_text(json.dumps(two))
    load_spec(tmp_path / "two.json")
    factors, good = SPEC["factors"], SPEC["cases"][0]
    for bad in ({"factors": [{**factors[2], "high": {"label": "", "multiplier": 2, "value": 1}}]},
                {"factors": [{"id": "x", "label": "", "parameters": [], "reference": "r"}]},  # neither levels nor switching
                {"factors": factors, "cases": [{"id": "sc", "label": "", "economic": {"set": {}}}]},  # clashes with a factor
                {"factors": factors, "cases": [good, good]},
                {"factors": factors, "cases": [{"id": "x", "label": "", "economic": {"factor": "treat", "level": "low"}}]},
                {"factors": factors, "cases": [{"id": "x", "label": "", "economic": {"set": {}}, "biology": {}}]},
                {"factors": factors, "cases": [{"id": "x", "label": "", "biology": {"fcr": 1.1}}]},
                {"factors": factors, "cases": [{"id": "x", "label": "", "biology": {"closed_mortality": None}}]}):
        (tmp_path / "bad.json").write_text(json.dumps(bad))
        with pytest.raises((ValueError, KeyError)):
            load_spec(tmp_path / "bad.json")
    with pytest.raises(KeyError, match="matches no parameter"):
        scaled(params, ["nope.*"], 2, "")


def test_switching_values_make_the_gap_zero(tmp_path):
    params = _sensitivity_params(tmp_path)
    data = pd.concat([rows(treated_kg=400_000).assign(scenario_id="conventional"),
                      rows().assign(scenario_id="semi_closed")], ignore_index=True)
    plants = {"conventional": [("conventional", 2)], "semi_closed": [("semi_closed", 1)]}
    out, switching = run_cycle(data, plants, params, SPEC, 3)
    base = out[out.case_id.eq("base")].set_index("scenario_id").lcop_nok_per_kg_round
    assert base["semi_closed"] > base["conventional"]
    sw = switching.set_index("factor")
    assert set(sw.index) == {"rate", "treat", "sc_switch"}  # only factors with a switching rule
    for factor in ("sc_switch", "treat"):
        k = sw.loc[factor, "switching_multiplier"]
        assert 0 < k < math.inf
        f = next(f for f in SPEC["factors"] if f["id"] == factor)
        at = costs(data, plants, scaled(params, f["parameters"], k, ""), 3)
        assert at["semi_closed"]["lcop_nok_per_kg_round"] == pytest.approx(at["conventional"]["lcop_nok_per_kg_round"])
    assert sw.loc["sc_switch", "switching_multiplier"] < 1 and sw.loc["treat", "switching_multiplier"] > 1
    # A non-linear factor: the grid crossing is interpolated, so the gap there is close to zero.
    r = sw.loc["rate", "switching_value"]
    if math.isfinite(r):
        at = costs(data, plants, scaled(params, ["discount_rate_real_annual"], r / .05, ""), 3)
        assert abs(at["semi_closed"]["lcop_nok_per_kg_round"] - at["conventional"]["lcop_nok_per_kg_round"]) < .05
    assert linear_switch(1.0, 0.0) == math.inf and linear_switch(1.0, -.5) == 3.0 and linear_switch(1.0, 2.0) == .5
    assert linear_switch(1.0, .5) == math.inf  # would need a negative multiplier
    assert grid_switch([0, 1, 2, 3], [2, 1, -1, -2], 0) == pytest.approx(1.5)
    assert grid_switch([0, 1], [1, 2], 0) == math.inf


def test_project_sensitivity_file_is_valid():
    params = load_parameters(*[ROOT / f"config/economics/{n}.json" for n in ("shared", "technologies", "production_areas")])
    spec = load_spec(ROOT / "config/economics/sensitivity.json")
    for case_id, p in cases(params, spec) + [(c["id"], case_parameters(params, spec, c)) for c in spec["cases"]]:
        assert all(np.isfinite(v.value) for v in p.values() if not isinstance(v.value, list)), case_id


def test_licence_charged_on_standing_biomass_in_production_weeks_only(tmp_path):
    params = write_params(tmp_path, r=0.07)
    book = ledger(rows(), [("conventional", 2)], params, fallow_weeks=4)
    weekly = weekly_from_annual(200_000 * 0.07, 0.07)
    assert book.licence.iloc[1:11].tolist() == pytest.approx([520 * weekly] * 10)
    assert book.licence.iloc[11:].sum() == 0 and book.licence.iloc[0] == 0  # fallow frees MTB
    result = evaluate(book, params)
    # 10 weeks x 520 t = 100 tonne-years; 1,000 t live harvested.
    assert result["mtb_tonne_years"] == pytest.approx(100)
    assert result["live_t_per_mtb_tonne_year"] == pytest.approx(10)
    assert result["lcop_licence"] > 0


def test_staged_cohort_charges_each_site_only_while_occupied(tmp_path):
    params = write_params(tmp_path)
    staged = rows(weeks=10).assign(stage=["nursery"] * 4 + ["growout"] * 6)
    staged.loc[3, "moved_biomass_kg"] = 520_000
    plant = [("semi_closed", 1), ("conventional", 2)]
    book = ledger(staged, plant, params, fallow_weeks=3)
    nursery_capital, nursery_maint, _ = annual_plant_costs([plant[0]], params)
    growout_capital, growout_maint, _ = annual_plant_costs([plant[1]], params)
    site_capital, site_maint = annual_site_costs(params)
    # Nursery: weeks 1-6 (4 production + 2 weeks between batches); grow-out cage: weeks 5-13;
    # the shared feed barge and workboats once, weeks 1-13 (not twice in the overlap, weeks 5-6).
    assert book.infrastructure_capital.sum() == pytest.approx(
        (nursery_capital * 6 + growout_capital * 9 + site_capital * 13) / 52)
    assert book.infrastructure_operation.sum() == pytest.approx(
        (nursery_maint * 6 + growout_maint * 9 + site_maint * 13
         + annual_plant_costs([plant[0]], params)[2] * 4 + annual_plant_costs([plant[1]], params)[2] * 6) / 52)
    assert book.labour.sum() == pytest.approx((annual_labour([plant[0]], params) * 6
                                               + annual_labour([plant[1]], params) * 9) / 52 + OUTPUT_LABOUR)
    # Transfer by well-boat at the end of the last nursery week: 520 t moved at 1 NOK/kg.
    assert book.well_boat.tolist()[4] == pytest.approx(520_000) and book.well_boat.sum() == pytest.approx(520_000)
    result = evaluate(book, params)
    # The cohort repeats when the grow-out site is free: 6 production + 3 fallow weeks.
    assert result["cycle_weeks"] == 9
    assert result["round_t_per_year"] == pytest.approx(800 * 52 / 9)


def test_lice_prevention_charged_on_growth_in_open_nets(tmp_path):
    params = write_params(tmp_path)
    name = "preventive_lice_cost_nok_per_kg_round"
    params[name] = Parameter(name, 1, "NOK/kg", "test", "data")
    # 1,000 t live harvested / 1.25 = 800 t round.
    assert ledger(rows(), [("conventional", 2)], params, 0).lice_prevention.sum() == pytest.approx(800_000)
    assert ledger(rows(), [("submerged", 2)], params, 0).lice_prevention.sum() == pytest.approx(800_000)
    assert ledger(rows(), [("semi_closed", 1)], params, 0).lice_prevention.sum() == 0
    # Staged: 120 t stocked, 520 t moved to the open cage, 1,000 t harvested -> 480 of 880 t grown in the open net.
    staged = rows(weeks=10).assign(stage=["nursery"] * 4 + ["growout"] * 6)
    staged.loc[0, "biomass_start_kg"] = 120_000
    staged.loc[3, "moved_biomass_kg"] = 520_000
    book = ledger(staged, [("semi_closed", 1), ("conventional", 2)], params, 0)
    assert book.lice_prevention.sum() == pytest.approx(800_000 * 480 / 880)


def test_red_area_capacity_is_free_only_in_qualifying_units(tmp_path):
    params = write_params(tmp_path, r=0.07)
    weekly = weekly_from_annual(200_000 * 0.07, 0.07)
    # The unit holds up to the holder's cut capacity on cut capacity each week (520 t standing here).
    free = 200.0
    closed = ledger(rows(), [("semi_closed", 1)], params, fallow_weeks=0, cut_capacity_t=free)
    open_ = ledger(rows(), [("conventional", 2)], params, fallow_weeks=0, cut_capacity_t=free)
    assert closed.licence.iloc[1:11].tolist() == pytest.approx([(520 - free) * weekly] * 10)
    assert open_.licence.iloc[1:11].tolist() == pytest.approx([520 * weekly] * 10)
    assert evaluate(closed, params)["protected_mtb_tonne_years"] == pytest.approx(10 * free / 52)
    # More cut capacity than biomass: the whole unit is free, never more.
    whole = ledger(rows(), [("semi_closed", 1)], params, fallow_weeks=0, cut_capacity_t=5_000)
    assert whole.licence.iloc[1:11].sum() == pytest.approx(0)
    staged = rows().assign(stage=["nursery"] * 4 + ["growout"] * 6)
    book = ledger(staged, [("semi_closed", 1), ("conventional", 2)], params, fallow_weeks=0, cut_capacity_t=free)
    assert book.protected_mtb_t.iloc[1:11].tolist() == pytest.approx([free] * 4 + [0] * 6)


def test_average_treatment_prices_match_treatment_averages_json():
    params = load_parameters(ROOT / "config/economics/shared.json")
    averages = json.loads((ROOT / "data/sites/treatment_averages.json").read_text(encoding="utf-8"))
    price = lambda method: params[f"treatment_cost_nok_per_kg_treated.{method}"].value
    def weighted(weights):
        return sum(w * price(PRICED_AS.get(m, m)) for m, w in weights.items())
    for name in ("nonmedicinal_average", "national_average"):
        assert price(name) == pytest.approx(weighted(averages[name]["weights"]), abs=.001)


def test_red_area_cut_capacity_is_a_scenario_not_the_base_case():
    """Base case: no site uses its holder's cut capacity (decision 2026-12-08); the share scales K."""
    from run_all import PARAMETER_FILES, cut_capacity
    params = load_parameters(*PARAMETER_FILES)
    row = pd.Series({"holder_cut_capacity_t": 1181.0})
    assert value(params, "red_area_cut_capacity_share") == 0
    assert cut_capacity(row, params) == 0
    params["red_area_cut_capacity_share"] = Parameter("red_area_cut_capacity_share", 1.0, "share", "test", "scenario")
    assert cut_capacity(row, params) == 1181.0
