from dataclasses import replace

import pandas as pd
import pytest

from aquaculture_model import ModelConfig
from economics.model import (
    EconomicsConfig,
    _capital_costs,
    _semi_closed_production_kg,
    _treatment_cage_equivalents,
    calculate_economic_comparison,
)
from economics.report import (
    _cost_per_kg_rows,
    _duration,
    _growth_chart_svg,
    _mortality_chart_svg,
    _number,
    _production_time_rows,
    _scenario_linestyle,
    _table,
    _time_series_chart_svg,
)


def test_smolt_and_transfer_costs_are_single_cycle_items():
    config = EconomicsConfig()
    weekly = pd.DataFrame({
        "scenario_id": ["semi_closed_to_open"],
        "cycle_id": [5],
        "date": [pd.Timestamp("2023-01-01")],
        "stage": ["nursery"],
        "stage_cages": [1],
        "feed_kg": [100.0],
        "harvested_biomass_kg": [100.0],
        "harvested_fish": [10.0],
        "biomass_growth_kg": [50.0],
    })
    summary = pd.DataFrame([{
        "scenario_id": "semi_closed_to_open",
        "cycle_id": 5,
        "policy_status": "target_not_reached_within_input",
        "observed_start_date": pd.Timestamp("2023-01-01"),
        "observed_fallow_start": pd.Timestamp("2024-04-08"),
        "first_harvest_date": pd.NaT,
        "end_date": pd.Timestamp("2024-08-19"),
        "transfer_date": pd.Timestamp("2024-01-01"),
        "remaining_biomass_kg": 100.0,
        "growout_cages": 6,
    }])
    transfers = pd.DataFrame([{
        "scenario_id": "semi_closed_to_open",
        "cycle_id": 5,
        "status": "transferred",
    }])
    breakdown, prices = calculate_economic_comparison(
        weekly,
        summary,
        pd.DataFrame(),
        transfers,
        pd.DataFrame(columns=["date"]),
        5,
        pd.Timestamp("2023-01-01"),
        pd.Timestamp("2024-08-19"),
        replace(ModelConfig(), initial_fish=600_000),
        config,
    )
    row = breakdown.iloc[0]
    assert row.smolt_purchase_weight_g == 100
    assert row.smolt_cost_kr == pytest.approx(600_000 * 25.01)
    assert row.transfer_event_count == 1
    assert row.transfer_cost_kr == 100_000
    assert row.semi_closed_operating_premium_kr == 50
    assert len(prices) == 3
    assert prices.salmon_price_kr_per_kg.tolist() == [75, 100, 125]
    assert (prices.profit_kr.diff().dropna() > 0).all()


def test_semi_closed_operating_premium_applies_to_full_semi_closed_production():
    weekly = pd.DataFrame({
        "stage": ["whole_cycle"] * 3,
        "biomass_growth_kg": [12_000.0, 18_000.0, 20_000.0],
    })
    assert _semi_closed_production_kg("semi_closed", weekly) == pytest.approx(50_000)
    assert _semi_closed_production_kg("conventional_matched", weekly) == 0


def test_semi_closed_to_open_premium_only_applies_to_nursery_growth():
    weekly = pd.DataFrame({
        "stage": ["nursery", "nursery", "growout"],
        "biomass_growth_kg": [12_000.0, 18_000.0, 40_000.0],
    })
    assert _semi_closed_production_kg("semi_closed_to_open", weekly) == pytest.approx(30_000)


def test_capex_is_prorated_by_strategy_use_period():
    config = EconomicsConfig()
    scenario_weekly = pd.DataFrame({
        "stage": ["nursery", "growout"],
        "stage_cages": [1, 6],
    })
    summary = pd.Series({"transfer_date": pd.Timestamp("2023-07-01")})
    costs = _capital_costs(
        "semi_closed_to_open",
        scenario_weekly,
        summary,
        pd.Timestamp("2023-01-01"),
        pd.Timestamp("2024-01-01"),
        config,
    )
    assert costs["semi_closed_investment_kr"] == 60_000_000
    assert costs["growout_investment_kr"] == 18_000_000
    assert costs["semi_closed_capex_days"] + costs["growout_capex_days"] == 365
    assert costs["capex_investment_kr"] == 78_000_000


def test_staged_submerged_capex_uses_submerged_rate_for_growout():
    config = EconomicsConfig()
    scenario_weekly = pd.DataFrame({
        "stage": ["nursery", "growout"],
        "stage_cages": [1, 6],
    })
    summary = pd.Series({
        "transfer_date": pd.Timestamp("2023-07-01"),
        "growout_technology": "submerged",
    })
    costs = _capital_costs(
        "semi_closed_to_submerged",
        scenario_weekly,
        summary,
        pd.Timestamp("2023-01-01"),
        pd.Timestamp("2024-01-01"),
        config,
    )
    assert costs["semi_closed_investment_kr"] == 60_000_000
    assert costs["growout_investment_kr"] == 60_000_000
    assert costs["growout_technology"] == "submerged"
    assert costs["capex_investment_kr"] == 120_000_000
    assert costs["semi_closed_capex_days"] + costs["growout_capex_days"] == 365


def test_treatment_cost_uses_reported_cage_count_and_skips_removed_episode():
    source = pd.DataFrame({
        "date": [pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-08")],
        "intervention_count": [1, 1],
        "intervention_methods": ["mekanisk behandling", "termisk behandling"],
        "intervention_notes": ["Antall merder: 2", "deler av lokaliteten"],
    })
    weekly = pd.DataFrame({
        "date": source.date,
        "stage_cages": [6, 6],
    })
    audit = pd.DataFrame([{
        "scenario_id": "submerged",
        "cycle_id": 5,
        "date": source.date.iloc[1],
        "eligible": True,
        "retained": False,
    }])
    cages = _treatment_cage_equivalents(
        source, weekly, audit, "submerged", 5, ModelConfig(cages=6)
    )
    assert cages == pytest.approx(2)


def test_unknown_treatment_coverage_is_not_silently_priced_as_zero():
    source = pd.DataFrame({
        "date": [pd.Timestamp("2024-01-01")],
        "intervention_count": [1],
        "intervention_methods": ["mekanisk behandling"],
        "intervention_notes": ["scope unavailable"],
    })
    with pytest.raises(ValueError, match="unknown cage coverage"):
        _treatment_cage_equivalents(
            source,
            pd.DataFrame({"date": source.date, "stage_cages": [6]}),
            pd.DataFrame(),
            "conventional_matched",
            5,
            ModelConfig(cages=6),
        )


def test_report_number_and_duration_formatting_is_readable():
    assert _number(2_717_096.3, 1) == "2 717 096,3"
    assert _duration(553) == "1 år 6 mnd. 8 dager"
    assert _duration(float("nan")) == "–"
    assert _duration(float("nan"), missing="Ikke ferdig slaktet") == "Ikke ferdig slaktet"


def test_production_time_rows_split_staged_strategies_and_only_total_single_phase():
    rows = _production_time_rows(pd.DataFrame([
        {
            "scenario_id": "semi_closed_to_open_700g",
            "production_days_to_last_harvest": 553,
            "days_from_transfer_to_last_harvest": 420,
        },
        {
            "scenario_id": "submerged",
            "production_days_to_last_harvest": 518,
            "days_from_transfer_to_last_harvest": float("nan"),
        },
    ]))

    assert rows == [
        [
            "Semi-lukket → åpen (700 g)",
            "4 mnd. 13 dager",
            "1 år 1 mnd. 25 dager",
            "1 år 6 mnd. 8 dager",
        ],
        ["Nedsenkbar merd", "", "", "1 år 5 mnd. 3 dager"],
    ]


def test_report_table_can_tag_rows_for_sale_price_filter():
    table = _table(
        ["Pris", "Profitt"],
        [["70 kr/kg", "10 kr"], ["80 kr/kg", "20 kr"]],
        row_sale_prices=["70.0", "80.0"],
    )
    assert 'data-sale-price="70.0"' in table
    assert 'data-sale-price="80.0"' in table
    with pytest.raises(ValueError, match="Each table row"):
        _table(["Pris"], [["70 kr/kg"]], row_sale_prices=[])


def test_cost_per_kg_rows_use_harvested_biomass_and_handle_no_harvest():
    cost_columns = [
        ("smolt_cost_kr", "Smolt"),
        ("feed_cost_kr", "Fôr"),
    ]
    rows = _cost_per_kg_rows(
        pd.DataFrame([
            {
                "scenario_id": "conventional_matched",
                "harvested_biomass_kg": 200.0,
                "smolt_cost_kr": 400.0,
                "feed_cost_kr": 600.0,
                "total_cost_kr": 1000.0,
            },
            {
                "scenario_id": "submerged",
                "harvested_biomass_kg": 0.0,
                "smolt_cost_kr": 100.0,
                "feed_cost_kr": 200.0,
                "total_cost_kr": 300.0,
            },
        ]),
        cost_columns,
    )

    assert rows == [
        ["Åpen merd", "2,00 kr/kg", "3,00 kr/kg", "5,00 kr/kg"],
        ["Nedsenkbar merd", "–", "–", "–"],
    ]


def test_growth_chart_shows_weight_and_harvest_quantity():
    chart = _growth_chart_svg(pd.DataFrame({
        "scenario_id": ["conventional_matched", "conventional_matched"],
        "state_date": pd.to_datetime(["2024-01-01", "2024-01-08"]),
        "weight_end_g": [4000.0, 5000.0],
        "harvested_biomass_kg": [0.0, 125_000.0],
        "transfer_occurred": [False, True],
    }))
    assert chart.startswith("<svg")
    assert "Vekst og slakt gjennom produksjonssyklusen" in chart
    assert "Åpen merd" in chart
    assert "Overføring" in chart


@pytest.mark.parametrize(
    ("scenario_id", "expected"),
    [
        ("conventional_matched", "--"),
        ("semi_closed_to_open", "--"),
        ("semi_closed_to_open_700g", "--"),
        ("semi_closed_to_submerged_700g", "-"),
        ("submerged", "-"),
        ("semi_closed", "-"),
    ],
)
def test_open_phase_scenarios_use_dashed_chart_lines(scenario_id, expected):
    assert _scenario_linestyle(scenario_id) == expected


def test_biomass_and_treatment_charts_show_comparative_time_series():
    weekly = pd.DataFrame({
        "scenario_id": ["conventional_matched"] * 2,
        "state_date": pd.to_datetime(["2024-01-08", "2024-01-15"]),
        "biomass_end_kg": [120_000.0, 135_000.0],
        "treatment_count": [1, 0],
        "transfer_occurred": [False, True],
    })
    biomass = _time_series_chart_svg(
        weekly,
        value_column="biomass_end_kg",
        title="Biomasse gjennom produksjonssyklusen",
        ylabel="Levende biomasse ved ukeslutt (tonn)",
        scale=1 / 1000,
    )
    treatments = _time_series_chart_svg(
        weekly,
        value_column="treatment_count",
        title="Antall lusebehandlinger gjennom produksjonssyklusen",
        ylabel="Kumulative behandlingshendelser",
        cumulative=True,
        step=True,
    )
    assert "<svg" in biomass and "Biomasse gjennom produksjonssyklusen" in biomass
    assert "Overføring" in biomass
    assert "<svg" in treatments and "Antall lusebehandlinger gjennom produksjonssyklusen" in treatments
    assert "Overføring" in treatments


def test_mortality_chart_uses_baseline_and_treatment_deaths():
    weekly = pd.DataFrame({
        "scenario_id": ["conventional_matched"] * 2,
        "state_date": pd.to_datetime(["2024-01-08", "2024-01-15"]),
        "fish_start": [1000.0, 970.0],
        "baseline_deaths": [10.0, 10.0],
        "treatment_deaths": [20.0, 10.0],
        "transfer_occurred": [False, True],
    })
    chart = _mortality_chart_svg(weekly)
    assert "<svg" in chart
    assert "Kumulativ dødelighet gjennom produksjonssyklusen" in chart
    assert "Overføring" in chart
