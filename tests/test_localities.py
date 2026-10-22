import json
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from aquaculture_model import ModelConfig, validate_cycles
from aquaculture_model.io import load_site_data
from aquaculture_model.localities import audit_site, compare_localities, discover_exports, site_config

ROOT = Path(__file__).resolve().parents[1]


def export(path, locality_id=42, temperatures=None):
    pd.DataFrame({
        "locality_id": [locality_id] * 5,
        "week_label": pd.date_range("2020-01-06", periods=5, freq="7D"),
        "is_fallow": [True, False, False, False, True],
        "temperature_celsius": temperatures or [10, 10, 10, 10, 10],
        "intervention_count": [0] * 5,
        "intervention_methods": [""] * 5,
        "intervention_notes": [""] * 5,
    }).to_csv(path, sep=";", index=False)


def setup():
    return dict(cages=4, cage_volume_m3=50000, initial_fish=100000,
                site_mab_kg=1000000, provenance="Declared test scenario")


def test_discovery_uses_contents_not_filename(tmp_path):
    export(tmp_path / "arbitrary.csv")
    (tmp_path / "notes.csv").write_text("name,value\na,b\n")
    assert discover_exports(tmp_path) == {42: tmp_path / "arbitrary.csv"}


def test_discovery_supports_multiple_ids_in_one_export(tmp_path):
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    export(first, 42)
    export(second, 43)
    combined = pd.concat([pd.read_csv(first, sep=";"), pd.read_csv(second, sep=";")])
    target = tmp_path / "combined"
    target.mkdir()
    combined.to_csv(target / "sites.csv", sep=";", index=False)
    assert set(discover_exports(target)) == {42, 43}


def test_duplicate_locality_exports_rejected(tmp_path):
    export(tmp_path / "a.csv")
    export(tmp_path / "b.csv")
    with pytest.raises(ValueError, match="occurs in both"):
        discover_exports(tmp_path)


def test_partial_schema_rejected(tmp_path):
    (tmp_path / "incomplete.csv").write_text("locality_id;week_label\n42;2020-01-06\n")
    with pytest.raises(ValueError, match="missing time-series columns"):
        discover_exports(tmp_path)


def test_audit_excludes_imputed_temperatures_from_observed_statistics(tmp_path):
    path = tmp_path / "site.csv"
    export(path, temperatures=[8, 10, None, 18, 20])
    _, inventory, cycles = audit_site(path, 42)
    assert inventory["complete_cycles"] == 1
    assert inventory["active_temperature_observed_pct"] == pytest.approx(200 / 3)
    c = cycles.iloc[0]
    assert c.observed_temperature_mean_c == 14
    assert c.observed_temperature_weeks == 2
    assert c.missing_temperature_weeks == 1
    assert c.longest_missing_temperature_run_weeks == 1
    assert c.observed_weeks_above_14c == 1
    assert c.observed_weeks_at_or_above_18c == 1
    assert c.degree_days_weekly_approx == 7 * (10 + 14 + 18)
    assert c.degree_days_include_imputation


def test_unconfigured_sites_are_audited_without_inheriting_naveide(tmp_path):
    export(tmp_path / "site.csv")
    inventory, cycles, weekly, summary, configs = compare_localities(tmp_path, {})
    assert len(cycles) == 1
    assert inventory.iloc[0].replay_status == "pending_site_setup"
    assert weekly.empty and summary.empty and not configs


def test_multi_site_replay_keys_and_shared_biology(tmp_path):
    export(tmp_path / "a.csv", 42)
    export(tmp_path / "b.csv", 43)
    setups = {"42": setup(), "43": {**setup(), "cages": 8}}
    _, _, weekly, summary, configs = compare_localities(tmp_path, setups)
    assert len(summary) == 2 and len(weekly) == 6
    assert not summary.duplicated(["locality_id", "cycle_id"]).any()
    assert configs["42"].tgc_base == configs["43"].tgc_base == 2.8
    assert summary.mean_weight_at_observed_fallow_kg.nunique() == 1
    assert set(weekly.fish_per_cage.round(0)) != set()


@pytest.mark.parametrize("change", [{"tgc_base": 3}, {"cages": 0}, {"cages": 2.5}, {"initial_fish": float("nan")}, {"provenance": ""}])
def test_setup_rejects_biological_overrides_and_invalid_values(change):
    with pytest.raises(ValueError):
        site_config(ModelConfig(), 42, {**setup(), **change})


def test_setup_requires_site_attributes():
    with pytest.raises(ValueError, match="missing setup"):
        site_config(ModelConfig(), 42, {"provenance": "unknown"})


def test_multi_locality_runner_preserves_naveide_results():
    setups = json.loads((ROOT / "config/locality_setups.json").read_text())
    # Direct site-config path avoids depending on additional user files in data/.
    cfg = site_config(ModelConfig(), 11611, setups["11611"])
    site = load_site_data(ROOT / "data/lusekoordinering/naveide_timeseries.csv", 11611)
    actual, summary = validate_cycles(site, cfg)
    expected, expected_summary = validate_cycles(site, ModelConfig())
    assert_frame_equal(actual, expected)
    assert_frame_equal(summary, expected_summary)
