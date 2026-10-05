import importlib.util
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from aquaculture_model import ModelConfig, validate_cycles
from aquaculture_model.io import load_site_data

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("growth_analysis", ROOT / "run_growth_plausibility.py")
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


@pytest.fixture(scope="module")
def result():
    return analysis.analyse(ROOT / "data" / "lusekoordinering")


def test_growth_analysis_preserves_benchmark_and_omits_capacity_claims(result):
    summary, weekly = result
    _, expected = validate_cycles(load_site_data(ROOT / "data/lusekoordinering/naveide_timeseries.csv", 11611), ModelConfig())
    columns = ["cycle_id", "modeled_5kg_date", "mean_weight_at_observed_fallow_kg", "harvest_error_weeks"]
    actual = summary.loc[summary.locality_id.eq(11611), columns].reset_index(drop=True)
    assert_frame_equal(actual, expected[columns])
    assert "biomass_at_observed_fallow_kg" not in summary
    assert "mab_ok" not in weekly


def test_all_run_endpoints_and_missing_thresholds_are_preserved(result):
    summary, weekly = result
    for c in summary.itertuples():
        g = weekly.loc[weekly.locality_id.eq(c.locality_id) & weekly.cycle_id.eq(c.cycle_id)]
        assert len(g) == c.observed_cycle_length_weeks
        assert g.iloc[-1].state_date == c.observed_fallow_start
        crossings = g.loc[g.harvest_reached]
        if crossings.empty:
            assert pd.isna(c.modeled_5kg_date) and pd.isna(c.harvest_error_weeks)
        else:
            assert c.modeled_5kg_date == crossings.iloc[0].state_date


def test_treatment_ablation_cannot_reduce_growth_for_these_positive_temperatures(result):
    summary, weekly = result
    assert weekly.temperature_c.min() > 0
    assert (summary.treatment_weight_difference_kg >= -1e-12).all()
    no_events = summary.loc[summary.treatment_event_count.eq(0)]
    assert (no_events.treatment_weight_difference_kg == 0).all()


def test_aggregate_keeps_both_subsets_and_counts_unreached(result):
    summary, _ = result
    groups = analysis.aggregate(summary)
    all_runs = groups.loc[groups.subset.eq("all_detected_runs")]
    regular = groups.loc[groups.subset.eq("excluding_isolated_1_to_3_week_episodes")]
    assert all_runs.cycles.sum() == len(summary)
    assert regular.cycles.sum() == (~summary.isolated_active_episode_le_3_weeks).sum()
    assert (groups.reached_5kg + groups.not_reached_5kg == groups.cycles).all()
    assert groups.loc[groups.reached_5kg.eq(0), "median_error_among_crossings_weeks"].isna().all()
