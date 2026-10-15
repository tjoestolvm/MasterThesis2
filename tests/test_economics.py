"""Economic layer: parameter rules, discounting, ledger accounting and metrics.

All numbers here are synthetic test values, not proposed parameters.
"""
import json
import math
import pandas as pd
import pytest
from economics.parameters import load_parameters, missing, Parameter
from economics.metrics import annuity_factor, weekly_from_annual, discount, equivalent_annual, weekly_rate
from economics.cashflows import ledger, evaluate, infrastructure, annual_plant_costs, annual_labour, CATEGORIES


def p(value, status="assumption"):
    return {"value": value, "unit": "test", "source": "synthetic test value", "status": status}


def write_params(tmp_path, *, r=0.0, prices=(80,)):
    shared = {"discount_rate_real_annual": p(r), "live_to_gutted_yield": p(.8),
              "price_scenarios_nok_per_kg_gutted": p(list(prices), "scenario"), "feed_price_nok_per_kg": p(15),
              "smolt_price_nok_per_fish": p(10), "harvest_cost_nok_per_kg_gutted": p(5),
              "insurance_nok_per_kg_gutted": p(.5), "other_operating_cost_nok_per_kg_gutted": p(2),
              "treatment_cost_nok_per_cage_treatment": p(100_000), "site_fte": p(5),
              "labour_cost_nok_per_fte": p(1_040_000), "electricity_price_nok_per_kwh": p(1),
              "mtb_price_nok_per_tonne": p(200_000), "transfer_cost_nok_per_transfer": p(100_000)}
    def item(i, n): return {"investment_nok": p(i), "economic_life_years": p(n)}
    def opex(fte=0, kwh=0, closed=0): return {"maintenance_share_of_investment_per_year": p(.05),
                                              "energy_kwh_per_cage_year": p(kwh), "extra_fte_per_site": p(fte),
                                              "meets_closed_unit_conditions": p(closed)}
    tech = {"site": {"feed_barge": item(20_000_000, 10)}, "site_maintenance_share_of_investment_per_year": p(.05),
            "conventional": {"per_cage": {"ring": item(2_000_000, 8), "net": item(300_000, 3)}, **opex()},
            "submerged": {"per_cage": {"extra": item(1_000_000, 10)}, **opex()},
            "semi_closed": {"per_cage": {"cage": item(60_000_000, 15)}, **opex(fte=1, kwh=520_000, closed=1)}}
    (tmp_path / "shared.json").write_text(json.dumps(shared))
    (tmp_path / "tech.json").write_text(json.dumps(tech))
    return load_parameters(tmp_path / "shared.json", tmp_path / "tech.json")


def rows(weeks=10, harvest_kg=1_000_000.0, treated_cages=0.0):
    df = pd.DataFrame(dict(week_index=range(weeks), smolts_stocked=0.0, feed_kg=1000.0, biomass_start_kg=520_000.0,
                           treated_cages=0.0, harvested_live_biomass_kg=0.0))
    df.loc[0, "smolts_stocked"] = 100_000
    df.loc[weeks - 1, "harvested_live_biomass_kg"] = harvest_kg
    df.loc[2, "treated_cages"] = treated_cages
    return df


def test_parameter_rules(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"x": {"value": None, "unit": "u", "source": "", "status": "missing"},
                                                 "_comment": "ignored", "g": {"y": p(1)}}))
    params = load_parameters(tmp_path / "a.json")
    assert missing(params) == ["x"] and "g.y" in params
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
    book = ledger(rows(treated_cages=3), [("conventional", 2)], params, fallow_weeks=4)
    assert len(book) == 1 + 10 + 4 and book.time_weeks.iloc[-1] == 14
    assert book.feed.sum() == pytest.approx(10 * 1000 * 15)
    assert book.smolts.sum() == book.smolts.iloc[0] == pytest.approx(100_000 * 10)
    assert book.treatments.sum() == pytest.approx(3 * 100_000)
    assert book.gutted_kg.sum() == pytest.approx(800_000)
    assert book.harvest.sum() == pytest.approx(800_000 * 5)
    assert book.other_operating.sum() == pytest.approx(800_000 * 2.5)
    assert book.labour.sum() == pytest.approx(5 * 1_040_000 * 14 / 52)
    capital = 20_000_000 / 10 + 2 * (2_000_000 / 8 + 300_000 / 3)
    assert book.infrastructure_capital.sum() == pytest.approx(capital * 14 / 52)
    maintenance = .05 * (20_000_000 + 2 * 2_300_000)
    assert book.infrastructure_operation.sum() == pytest.approx(maintenance * 14 / 52)
    result = evaluate(book, params)
    total = sum(book[c].sum() for c in CATEGORIES)
    assert result["lcop_nok_per_kg_gutted"] == pytest.approx(total / 800_000)
    assert sum(result[f"lcop_{c}"] for c in CATEGORIES) == pytest.approx(result["lcop_nok_per_kg_gutted"])
    assert result["eav_mnok_per_year_at_80"] == pytest.approx((80 * 800_000 - total) * 52 / 14 / 1e6)
    assert result["gutted_t_per_year"] == pytest.approx(800 * 52 / 14)


def test_technology_specific_plant_costs(tmp_path):
    params = write_params(tmp_path)
    conv_capital, _, _ = annual_plant_costs([("conventional", 6)], params)
    sub_capital, _, _ = annual_plant_costs([("submerged", 6)], params)
    # Submerged = conventional components + its own extra investment.
    assert sub_capital - conv_capital == pytest.approx(6 * 1_000_000 / 10)
    _, maintenance, energy = annual_plant_costs([("semi_closed", 1)], params)
    assert maintenance == pytest.approx(.05 * 20_000_000 + .05 * 60_000_000)
    assert energy == pytest.approx(520_000 * 1)
    # Pumps run only while fish are in the sea: no energy in fallow weeks.
    book = ledger(rows(), [("semi_closed", 1)], params, fallow_weeks=4)
    fallow = book.phase.eq("fallow")
    assert book.loc[fallow, "infrastructure_operation"].sum() == pytest.approx(maintenance * 4 / 52)
    assert book.infrastructure_operation.sum() == pytest.approx(maintenance * 14 / 52 + energy * 10 / 52)
    # Extra staffing is counted once per distinct technology at the site.
    assert annual_labour([("semi_closed", 1), ("conventional", 6)], params) == pytest.approx(6 * 1_040_000)


def test_discounting_raises_cost_of_early_spending(tmp_path):
    flat = evaluate(ledger(rows(), [("conventional", 1)], write_params(tmp_path), 4), write_params(tmp_path))
    params = write_params(tmp_path, r=.1)
    discounted = evaluate(ledger(rows(), [("conventional", 1)], params, 4), params)
    assert discounted["lcop_smolts"] > flat["lcop_smolts"]


def test_unharvested_scenario_has_no_cost_per_kg(tmp_path):
    params = write_params(tmp_path)
    result = evaluate(ledger(rows(harvest_kg=0.0), [("conventional", 1)], params, 4), params)
    assert result["status"] == "not_harvested"
    assert math.isnan(result["lcop_nok_per_kg_gutted"]) and math.isnan(result["eav_mnok_per_year_at_80"])


def test_staged_infrastructure_counts_both_stages():
    manifest = {"strategies": [{"scenario_id": "a", "technology": "conventional"},
                               {"scenario_id": "s", "technology": "staged", "nursery": {"technology": "semi_closed"},
                                "growout": {"technology": "conventional"}}],
                "effective_model_configs": {"a": {"cages": 6}, "s": {"nursery": {"cages": 1}, "growout": {"cages": 6}}}}
    assert infrastructure(manifest) == {"a": [("conventional", 6)], "s": [("semi_closed", 1), ("conventional", 6)]}


def test_project_parameter_files_are_valid():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "config/economics"
    params = load_parameters(root / "shared.json", root / "technologies.json", root / "sites.json")
    for name, param in params.items():
        assert param.status == "missing" or param.source.strip(), name


def test_sensitivity_cases_override_one_thing_at_a_time(tmp_path):
    from economics.sensitivity import load_cases, apply_case, run_cases
    params = write_params(tmp_path)
    (tmp_path / "s.json").write_text(json.dumps({"cases": [
        {"id": "r", "label": "rate", "parameters": {"discount_rate_real_annual": .1}},
        {"id": "f", "label": "fallow", "parameters": {"sites.{site}.fallow_weeks": 2}},
        {"id": "c", "label": "cages", "cages": {"a": 4}}]}))
    params["sites.x.fallow_weeks"] = Parameter("sites.x.fallow_weeks", 4, "weeks", "test", "data")
    cases = load_cases(tmp_path / "s.json", "x")
    assert cases[1]["parameters"] == {"sites.x.fallow_weeks": 2}
    changed = apply_case(params, cases[0])
    assert changed["discount_rate_real_annual"].value == .1 and params["discount_rate_real_annual"].value == 0
    data = rows(treated_cages=2).assign(scenario_id="a")
    out = run_cases(data, {"a": [("conventional", 2)]}, params, cases, "x").set_index("case_id")
    assert out.loc["f", "cycle_weeks"] == 12 and out.loc["base", "cycle_weeks"] == 14
    assert out.loc["c", "lcop_treatments"] == pytest.approx(2 * out.loc["base", "lcop_treatments"])
    assert out.loc["c", "lcop_infrastructure_capital"] > out.loc["base", "lcop_infrastructure_capital"]
    with pytest.raises(KeyError):
        apply_case(params, {"id": "bad", "label": "", "parameters": {"nope": 1}})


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
    plant = [("semi_closed", 1), ("conventional", 2)]
    book = ledger(staged, plant, params, fallow_weeks=3)
    nursery_capital, _, _ = annual_plant_costs([plant[0]], params)
    growout_capital, _, _ = annual_plant_costs([plant[1]], params)
    # Nursery site: weeks 1-7 (4 production + 3 fallow); grow-out site: weeks 5-13.
    assert book.infrastructure_capital.sum() == pytest.approx((nursery_capital * 7 + growout_capital * 9) / 52)
    assert book.labour.sum() == pytest.approx((annual_labour([plant[0]], params) * 7
                                               + annual_labour([plant[1]], params) * 9) / 52)
    # One transfer cost, at the end of the last nursery week (week 4).
    assert book.transfer.tolist() == [0.0] * 4 + [100_000.0] + [0.0] * 9
    assert ledger(rows(weeks=10), [("conventional", 2)], params, fallow_weeks=3).transfer.sum() == 0
    result = evaluate(book, params)
    # Annual measures cover the whole cohort: 4 nursery + 6 grow-out + 3 fallow weeks.
    assert result["cycle_weeks"] == 13
    assert result["gutted_t_per_year"] == pytest.approx(800 * 52 / 13)


def test_red_area_capacity_is_free_only_in_qualifying_units(tmp_path):
    params = write_params(tmp_path, r=0.07)
    weekly = weekly_from_annual(200_000 * 0.07, 0.07)
    closed = ledger(rows(), [("semi_closed", 1)], params, fallow_weeks=0, protected_t=100)
    open_ = ledger(rows(), [("conventional", 2)], params, fallow_weeks=0, protected_t=100)
    assert closed.licence.iloc[1:11].tolist() == pytest.approx([(520 - 100) * weekly] * 10)
    assert open_.licence.iloc[1:11].tolist() == pytest.approx([520 * weekly] * 10)
    assert evaluate(closed, params)["protected_mtb_tonne_years"] == pytest.approx(1000 / 52)
    staged = rows().assign(stage=["nursery"] * 4 + ["growout"] * 6)
    book = ledger(staged, [("semi_closed", 1), ("conventional", 2)], params, fallow_weeks=0, protected_t=100)
    assert book.protected_mtb_t.iloc[1:11].tolist() == [100] * 4 + [0] * 6


def test_unntak_criteria():
    from economics.regulation import unntak_eligibility
    dates = pd.date_range("2023-03-27", periods=12, freq="7D")  # ISO weeks 13-24
    base = pd.DataFrame(dict(date=dates, medicinal_treatment=0.0, nonmedicinal_treatment=0.0,
                             adult_female_lice_proxy=0.05))
    assert unntak_eligibility(base)["unntak_eligible"]
    assert not unntak_eligibility(base.assign(nonmedicinal_treatment=[1.0] * 7 + [0.0] * 5))["unntak_eligible"]
    assert not unntak_eligibility(base.assign(medicinal_treatment=[1.0] * 2 + [0.0] * 10))["unntak_eligible"]
    one_high = base.copy(); one_high.loc[3, "adult_female_lice_proxy"] = 0.2
    assert unntak_eligibility(one_high)["unntak_lice_ok"]  # tolerated: one count >= 0.17
    run = base.copy(); run.loc[2:5, "adult_female_lice_proxy"] = 0.12
    assert not unntak_eligibility(run)["unntak_lice_ok"]  # four consecutive counts >= 0.10
    winter = base.assign(date=pd.date_range("2023-10-09", periods=12, freq="7D"), adult_female_lice_proxy=0.5)
    assert unntak_eligibility(winter)["unntak_lice_ok"]  # only weeks 13-39 count
