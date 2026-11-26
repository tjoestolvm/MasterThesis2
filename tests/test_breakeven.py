"""Break-even burden (run_breakeven.py) and the average treatments (build_site_inputs.py)."""
from pathlib import Path
import json
import math
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from build_site_inputs import method_effects, average, record_categories, AVERAGED_CATEGORIES
from run_breakeven import breakeven, summarise

ROOT = Path(__file__).resolve().parents[1]


def gaps(values, harvested=None):
    """One strategy's rows at burdens 0, 2, 4, ...; NaN marks a burden that is not harvested."""
    burden = list(range(0, 2 * len(values), 2))
    return pd.DataFrame(dict(burden=burden, treatment_weeks_per_year=burden, gap_nok_per_kg=values,
                             both_harvested=[not math.isnan(v) for v in values]))


def test_censored_from_first_unharvested_burden():
    found, censored = breakeven(gaps([5, 3, float("nan"), -1]))
    assert math.isnan(found) and censored == 4


def test_break_even_interpolated_between_burdens():
    found, censored = breakeven(gaps([5, 3, -1]))
    assert found == pytest.approx(2 + 2 * 3 / 4) and math.isnan(censored)


def test_cheaper_without_treatments_breaks_even_at_zero():
    assert breakeven(gaps([-1, -2, -3]))[0] == 0
    assert all(math.isnan(x) for x in breakeven(gaps([5, 4, 3])))  # none within the sweep


def test_break_even_on_realised_rate_not_scheduled_burden():
    """Treatments lengthen the cycle: the crossing is read on the realised weeks per year with fish."""
    g = gaps([5, 3, -1]).assign(treatment_weeks_per_year=[0, 1.8, 3.6])
    assert breakeven(g)[0] == pytest.approx(1.8 + 1.8 * 3 / 4)


def test_summarise_builds_gap_and_harvest_flags():
    rows = [("conventional", 0, 50., "harvested", 0, 52), ("conventional", 2, 52., "harvested", 2, 52),
            ("semi_closed", 0, 54., "harvested", 0, 50), ("semi_closed", 2, 54., "harvested", 0, 50)]
    data = pd.DataFrame(rows, columns=["scenario_id", "burden", "lcop_nok_per_kg_round", "policy_status",
                                       "treatment_weeks", "production_weeks"]).assign(
        key="cycle", locality_id=1, production_area_code=3)
    data, table = summarise(data)
    assert data.gap_nok_per_kg.tolist() == [0, 0, 4, 2] and data.both_harvested.all()
    assert data.treatment_weeks_per_year.tolist() == [0, 2, 0, 2]  # the conventional rate on every row
    row = table.iloc[0]
    assert row.scenario_id == "semi_closed" and row.gap_at_0 == 4 and math.isnan(row.breakeven_weeks_per_year)


@pytest.mark.skipif(not (ROOT / "data/sites/treatment_averages.json").exists(), reason="run build_site_inputs.py first")
def test_average_treatments_recomputed_from_their_weights():
    cfg = ModelConfig()
    averages = json.loads((ROOT / "data/sites/treatment_averages.json").read_text(encoding="utf-8"))
    effects = {name: method_effects(name, cfg) for name in (*AVERAGED_CATEGORIES, "nonmedicinal_average")}
    for name in ("nonmedicinal_average", "national_average"):
        result = average(pd.Series(averages[name]["weights"]), effects, cfg)
        for field in ("fasting_days", "delta_tgc", "mortality_daily"):
            assert result[field] == pytest.approx(averages[name][field], rel=1e-4)


def test_average_records_classified_as_in_the_engine():
    """Baths as treatment_events: product category only for a lone identified bath; no type -> its action."""
    nan = float("nan")
    t = pd.DataFrame({"Lokalitetsnummer": [1, 1, 2, 3, 4, 4, 5],
                      "År": 2024, "Uke": 10,
                      "Type behandling": ["badebehandling", "fôrbehandling", "badebehandling", "badebehandling",
                                          "badebehandling", "badebehandling", nan],
                      "Tiltak": ["medikamentell", "medikamentell", "medikamentell", "medikamentell",
                                 "medikamentell", "medikamentell", "ikke-medikamentell"],
                      "Virkestoff": ["Azamethiphos", "Emamectin benzoat", "Annet virkestoff", nan,
                                     "Hydrogenperoksid", "Hydrogenperoksid", nan]})
    assert record_categories(t, ModelConfig()).tolist() == [
        "unresolved", "feed", "unresolved", "unresolved", "unresolved", "unresolved", "nonmedicinal_average"]
    lone = t.iloc[[2]].assign(Virkestoff="Hydrogenperoksid")
    assert record_categories(lone, ModelConfig()).tolist() == ["hydrogen_peroxide"]
    assert method_effects("unresolved", ModelConfig())[2] == 0
