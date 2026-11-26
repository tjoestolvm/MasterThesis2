"""Site-level results: gaps, aggregation to sites, break-even per site and the decision rules."""
import numpy as np
import pandas as pd
import pytest
from results import sites, decisions, context
from results.sites import STRATEGIES


def summary_rows(key, site, po, lcop, stocked="2021-03-01"):
    """One cycle's summary rows: conventional at `lcop`, each alternative at lcop + its gap."""
    rows = []
    for i, sid in enumerate(STRATEGIES):
        cost = lcop + (0 if sid == "conventional" else lcop_gap(sid))
        row = dict(key=key, locality_id=site, locality_name=f"site {site}", production_area_code=po,
                   stocked=pd.Timestamp(stocked), scenario_id=sid, site_cages_source="nytek",
                   mean_temperature_c=9.0, treatment_weeks=8 if sid == "conventional" else 2, days_to_harvest=364,
                   background_deaths_percent=7.0, treatment_deaths_percent=1.0, round_t_per_year=1000.0,
                   lice_exposure_ratio=0.1 if sid == "submerged" else np.nan, lcop_nok_per_kg_round=cost)
        for item in sites.ITEMS:
            row[f"lcop_{item}"] = cost / len(sites.ITEMS)
        for price in sites.PRICES:
            row[f"eav_mnok_per_year_at_{price}"] = price - cost
        rows.append(row)
    return rows


def lcop_gap(sid):
    return {"submerged": -1.0, "semi_closed": 2.0}.get(sid, 3.0)


@pytest.fixture
def summary():
    rows = summary_rows("1_2021", 1, 3, 70) + summary_rows("1_2023", 1, 3, 72, "2023-03-01") + summary_rows("2_2021", 2, 6, 80)
    return pd.DataFrame(rows)


def test_gaps_are_alternative_minus_conventional(summary):
    g = sites.gaps(summary)
    assert g.loc["1_2021", "submerged"] == pytest.approx(-1.0)
    assert g.loc["2_2021", "semi_closed"] == pytest.approx(2.0)


def test_site_is_the_mean_over_its_cycles(summary):
    cycles = sites.cycle_results(summary)
    breakeven = pd.DataFrame(dict(key=["1_2021", "1_2023", "2_2021"], locality_id=[1, 1, 2], scenario_id="submerged",
                                  gap_at_0=[1.0, 2.0, 1.5], breakeven_weeks_per_year=[4.0, np.nan, 6.0],
                                  censored_from=[np.nan, np.nan, np.nan]))
    positions = pd.DataFrame(dict(lat=[60.0, 65.0], lon=[5.0, 12.0]), index=pd.Index([1, 2], name="locality_id"))
    predictions = pd.DataFrame(dict(predicted_treatment_weeks_per_year=[5.0, 3.0]), index=pd.Index([1, 2], name="locality_id"))
    site = sites.site_results(cycles, breakeven, positions, predictions)
    assert site.loc[1, "cycles"] == 2 and site.loc[2, "cycles"] == 1
    assert site.loc[1, "lcop_conventional"] == pytest.approx(71.0)
    assert site.loc[1, "treatment_weeks_per_year"] == pytest.approx(8.0)  # 8 weeks in 52 weeks (364 days)
    assert np.isinf(site.loc[1, "breakeven_submerged"])  # median of 4 and no crossing (inf) is inf
    assert site.loc[2, "breakeven_submerged"] == pytest.approx(6.0)
    assert site.loc[1, "gap_at_zero_burden_submerged"] == pytest.approx(1.5)
    assert site.cheapest.eq("submerged").all()  # submerged is 1 NOK/kg cheaper everywhere
    assert site.loc[1, "cheapest_changes"] == False and pd.isna(site.loc[2, "cheapest_changes"])
    assert site.loc[2, "lat"] == 65.0 and site.loc[2, "predicted_treatment_weeks_per_year"] == 3.0


def test_winner_stability_costs_the_earlier_choice_in_the_later_cycle():
    keys = ["a1", "a2", "a3", "b1"]
    cycles = pd.DataFrame(dict(locality_id=[1, 1, 1, 2], production_area=[3, 3, 3, 6],
                               stocked=pd.to_datetime(["2020-03-01", "2022-03-01", "2024-03-01", "2021-03-01"]),
                               gap_submerged=[-1.0, 0.5, -2.0, -1.0], gap_semi_closed=[1.0, -0.5, 1.0, 1.0]),
                          index=pd.Index(keys, name="key")).iloc[::-1]  # order must not matter
    p = sites.winner_stability(cycles).set_index("key")
    assert list(p.index) == ["a1", "a2"]  # site 2 has one cycle: no pair
    assert p.loc["a1", "next_key"] == "a2" and p.loc["a1", "winner"] == "submerged"
    assert p.loc["a1", "next_winner"] == "semi_closed" and p.loc["a1", "changed"]
    assert p.loc["a1", "cost_previous"] == pytest.approx(1.0)  # submerged at +0.5 against semi-closed at -0.5
    assert p.loc["a2", "cost_previous"] == pytest.approx(3.0)  # semi-closed at +1 against submerged at -2
    # fixed choice: submerged (mean -0.83); conventional at 0 against the cheapest
    assert p.loc["a1", "cost_fixed"] == pytest.approx(1.0) and p.loc["a2", "cost_fixed"] == pytest.approx(0.0)
    assert p.cost_conventional.tolist() == pytest.approx([0.5, 2.0])


def site_frame():
    """Six sites in two areas; burden decides the cheapest system by construction."""
    burden = pd.Series([1.0, 3.0, 5.0, 7.0, 9.0, 11.0])
    frame = pd.DataFrame(dict(production_area=[3, 3, 3, 6, 6, 6], treatment_weeks_per_year=burden,
                              predicted_treatment_weeks_per_year=burden,
                              gap_submerged=4.0 - burden, gap_semi_closed=7.0 - 1.2 * burden))
    frame["cheapest"] = sites.cheapest(frame)
    return frame


def test_threshold_rule_and_cost():
    site = site_frame()
    choice = decisions.threshold_rule(site.treatment_weeks_per_year, 4.0, 6.0)
    assert list(choice) == ["conventional", "conventional", "submerged", "semi_closed", "semi_closed", "semi_closed"]
    cost = decisions.cost_of(choice, site)
    assert cost.iloc[0] == 0 and cost.iloc[2] == pytest.approx(-1.0) and cost.iloc[5] == pytest.approx(7 - 13.2)


def test_rules_are_scored_against_hindsight():
    site = site_frame()
    scores = decisions.evaluate(site, {"hindsight": site.cheapest, "conventional": pd.Series("conventional", index=site.index)})
    assert scores.loc["hindsight", "right"] == 1.0
    assert scores.loc["conventional", "saving"] == 0.0
    assert scores.loc["hindsight", "saving"] > 0


def test_site_without_prediction_is_left_out_of_the_predicted_rules():
    site = site_frame()
    site.loc[5, "predicted_treatment_weeks_per_year"] = float("nan")  # a semi-closed site; 0 would pick conventional
    scores = decisions.evaluate(site, decisions.rules(site, {"submerged": 4.0, "semi_closed": 6.0}))
    for rule in ("Predicted burden (Chapter 5) against the break-even burdens", "Predicted burden, thresholds tuned on the other areas"):
        assert scores.loc[rule, "n"] == 5
    pick = decisions.threshold_rule(site.predicted_treatment_weeks_per_year.iloc[:5], 4.0, 6.0)
    assert scores.loc["Predicted burden (Chapter 5) against the break-even burdens", "saving"] == pytest.approx(
        -decisions.cost_of(pick, site.iloc[:5]).mean())
    assert scores.loc["Reported burden against the break-even burdens", "n"] == 6


def test_tuned_rule_leaves_the_area_out():
    site = site_frame()
    choice = decisions.tuned_rule(site.treatment_weeks_per_year, site)
    assert set(choice) <= {"conventional", "submerged", "semi_closed"}
    assert len(choice) == len(site)


def test_generations_to_first_treatment(tmp_path):
    from aquaculture_model import ModelConfig
    from production_strategies.staged import louse_generations
    cfg = ModelConfig()
    for key, counts in {"a": [0, 0, 0, 2, 0, 1], "b": [0] * 6}.items():
        (tmp_path / "cycles" / key).mkdir(parents=True)
        rows = pd.DataFrame(dict(scenario_id="conventional", date=pd.date_range("2022-01-03", periods=6, freq="7D"),
                                 temperature_c=10.0, treatment_count=counts))
        other = rows.assign(scenario_id="semi_closed", temperature_c=5.0, treatment_count=1)
        pd.concat([other, rows]).to_csv(tmp_path / "cycles" / key / "weekly_results.csv", index=False)
    out = context.generations_to_first_treatment(tmp_path, pd.DataFrame(index=["a", "b"]), cfg).set_index("key")
    # three weeks at 10 C before the first treatment week (a 36-day generation: 0.19 per week)
    assert out.loc["a", "weeks_to_first_treatment"] == 3
    assert out.loc["a", "generations_to_first_treatment"] == pytest.approx(3 * louse_generations([10.0], cfg)[0])
    assert np.isnan(out.loc["b", "generations_to_first_treatment"])


def test_area_variance_splits_the_variance_between_and_within_areas():
    site = pd.DataFrame({"production_area": [1, 1, 2, 2], "gap_submerged": [0.0, 2.0, 4.0, 6.0]})
    v = context.area_variance(site, ["submerged"]).iloc[0]
    # Area means 1 and 5 around the overall mean 3: between 2 x 4 + 2 x 4 = 16 of the total 20.
    assert v.between_share == pytest.approx(16 / 20) and v.within_share == pytest.approx(4 / 20)
    assert v.sites == 4 and v.between_sd == pytest.approx(2.0) and v.within_sd == pytest.approx(1.0)


def test_sweep_reach_is_the_conventional_range_at_the_top_burden():
    runs = pd.DataFrame({"scenario_id": ["conventional", "conventional", "conventional", "submerged"],
                         "burden": [30, 30, 28, 30], "treatment_weeks_per_year": [21.0, 27.5, 30.0, 99.0]})
    assert sites.sweep_reach(runs) == (21.0, 27.5)
