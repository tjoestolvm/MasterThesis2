from dataclasses import replace
import math
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from aquaculture_model import ModelConfig, run_cohort, detect_cycles
from aquaculture_model.io import load_site_data
from aquaculture_model.mortality import treatment_mortality_probability
from aquaculture_model.treatments import treatment_events


def events(methods="termisk behandling", products="", notes="hele lokaliteten", count=1):
    return treatment_events(pd.Series(dict(intervention_methods=methods,
        intervention_products=products, intervention_notes=notes, intervention_count=count)), ModelConfig())


@pytest.mark.parametrize("method,product,rate", [
    ("termisk", "", .000766), ("mekanisk", "", .000646),
    ("ferskvann", "", .0000905), ("badebehandling", "Hydrogenperoksid", .000727),
    ("badebehandling", "Azamethiphos", .0000105),
])
def test_published_rates_converted_to_seven_day_loss(method, product, rate):
    expected = 1 - math.exp(-7 * rate)
    assert treatment_mortality_probability(events(method, product), ModelConfig()) == pytest.approx(expected)


def test_coverage_and_paired_max_without_cross_combining_severity():
    cfg = ModelConfig()
    e = events("termisk | ferskvann", notes="Antall merder: 2 | hele lokaliteten", count=2)
    thermal = 1 - math.exp(-7 * .000766)
    assert treatment_mortality_probability(e, cfg) == pytest.approx(.25 * thermal)
    assert treatment_mortality_probability(e + e, cfg) == treatment_mortality_probability(e, cfg)
    assert treatment_mortality_probability(events(notes="Antall merder: 0"), cfg) == 0
    assert treatment_mortality_probability([], cfg) == 0


@pytest.mark.parametrize("methods,products,count,categories", [
    ("mekanisk | badebehandling", "Hydrogenperoksid", 2, ["mechanical", "hydrogen_peroxide"]),
    ("badebehandling", "Azamethiphos | Deltamethrin", 1, ["medicinal"]),
    ("badebehandling", "Azamethiphos | Hydrogenperoksid", 1, ["unresolved"]),
    ("badebehandling | badebehandling", "Hydrogenperoksid | Deltamethrin", 2, ["unresolved", "unresolved"]),
    ("fôrbehandling | badebehandling", "Emamectin benzoat | Deltamethrin", 2, ["feed", "unresolved"]),
    ("badebehandling", "Annet virkestoff", 1, ["unresolved"]),
    ("badebehandling", "", 1, ["unresolved"]),
    ("annen behandling", "", 1, ["nonmedicinal_average"]),
    ("", "", 1, ["unresolved"]),
])
def test_product_mapping_does_not_assume_positional_alignment(methods, products, count, categories):
    e = events(methods, products, count=count)
    assert [x["category"] for x in e] == categories
    # An unresolved bath keeps the medicinal growth loss but adds no mortality.
    for x in e:
        if x["method"] == "bath" and x["category"] == "unresolved":
            assert x["delta_tgc"] == ModelConfig().delta_tgc_bath
    assert treatment_mortality_probability([x for x in e if x["category"] == "unresolved"], ModelConfig()) == 0


def test_end_week_deaths_feed_and_no_carryover_mortality():
    data = pd.DataFrame(dict(date=pd.date_range("2020-01-06", periods=3, freq="7D"),
        temperature_celsius=10, intervention_count=[1, 0, 0],
        intervention_methods=["termisk", "", ""], intervention_notes=["hele lokaliteten", "", ""]))
    cfg = ModelConfig()
    result, _ = run_cohort(data, cfg)
    first = result.iloc[0]
    after_baseline = first.fish_start * (1 - first.baseline_mortality_rate)
    assert first.treatment_deaths == pytest.approx(after_baseline * (1 - math.exp(-7 * .000766)))
    np.testing.assert_allclose(result.fish_end, result.fish_start - result.baseline_deaths - result.treatment_deaths)
    assert (result.treatment_deaths.iloc[1:] == 0).all()
    no_mortality, _ = run_cohort(data, replace(cfg, mortality_daily_thermal=0))
    np.testing.assert_array_equal(result.weight_end_g, no_mortality.weight_end_g)
    assert result.feed_kg.iloc[0] == no_mortality.feed_kg.iloc[0]
    assert (result.feed_kg.iloc[1:] < no_mortality.feed_kg.iloc[1:]).all()


def test_historical_growth_unchanged_and_death_balance():
    root = Path(__file__).resolve().parents[1]
    data = load_site_data(root / "tests/fixtures/naveide/naveide_timeseries.csv", 11611)
    cfg = ModelConfig()
    no_mortality = replace(cfg, **{f"mortality_daily_{m}": 0 for m in
                           ("thermal", "mechanical", "hydrogen_peroxide", "freshwater", "medicinal",
                            "nonmedicinal_average")})
    unresolved = 0
    for c in detect_cycles(data).query("complete_cycle").itertuples():
        # The site's own treatment records at a fixed temperature (temperatures come from PreventLice).
        active = data.loc[data.date.between(c.cycle_start, c.cycle_last_active_week)].assign(temperature_celsius=10.)
        result, _ = run_cohort(active, cfg)
        control, _ = run_cohort(active, no_mortality)
        np.testing.assert_array_equal(result.weight_end_g, control.weight_end_g)
        assert result.treatment_deaths.sum() > 0 and control.treatment_deaths.sum() == 0
        assert (result.fish_end + result.harvested_fish).iloc[-1] < (control.fish_end + control.harvested_fish).iloc[-1]
        assert (result.fish_end.iloc[-1] + result.harvested_fish.sum() + result.baseline_deaths.sum()
                + result.treatment_deaths.sum()) == pytest.approx(cfg.initial_fish)
        unresolved += result.treatment_categories.str.count("unresolved").sum()
    assert unresolved > 0
