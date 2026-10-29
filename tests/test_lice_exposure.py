"""Site-specific lice-exposure retention for submerged cages."""
from pathlib import Path
import math
import numpy as np
import pandas as pd
import pytest
from production_strategies.base import StrategyConfig
from production_strategies.submerged import lice_exposure_ratio, keep_lice_episode

ROOT = Path(__file__).resolve().parents[1]


def exponential_profile(weeks=4, decay=0.2, max_depth=19, start="2023-01-02"):
    days = pd.date_range(start, periods=7 * weeks, freq="D")
    return pd.DataFrame([dict(date=d, depth=z, meanCopDensity=math.exp(-decay * z))
                         for d in days for z in range(1, max_depth + 1)])


def test_ratio_uses_only_depths_with_data_and_never_extrapolates():
    profile = exponential_profile()  # data to 19 m
    dates = pd.date_range("2023-01-02", periods=4, freq="7D")
    ratio, weeks = lice_exposure_ratio(profile, dates, (15, 30), (1, 15))
    # The 15-30 m band is represented by its covered part, 15-19 m.
    expected = np.mean(np.exp(-0.2 * np.arange(15, 20))) / np.mean(np.exp(-0.2 * np.arange(1, 16)))
    assert weeks == 4 and ratio == pytest.approx(expected, rel=1e-9)
    # A profile that rises with depth is not amplified beyond the data.
    rising = profile.assign(meanCopDensity=np.exp(0.1 * profile.depth))
    ratio, _ = lice_exposure_ratio(rising, dates, (15, 30), (1, 15))
    assert ratio == pytest.approx(np.mean(np.exp(0.1 * np.arange(15, 20))) / np.mean(np.exp(0.1 * np.arange(1, 16))))


def test_ratio_weights_weeks_by_infection_pressure():
    low = exponential_profile(weeks=1)
    high = exponential_profile(weeks=1, start="2023-01-09")
    high["meanCopDensity"] *= 100
    # A high-pressure week with a flatter profile dominates the combined ratio.
    high["meanCopDensity"] *= np.exp(0.1 * high.depth)
    profile = pd.concat([low, high])
    dates = pd.to_datetime(["2023-01-02", "2023-01-09"])
    combined, _ = lice_exposure_ratio(profile, dates, (15, 30), (1, 15))
    flat, _ = lice_exposure_ratio(high, dates[1:], (15, 30), (1, 15))
    steep, _ = lice_exposure_ratio(low, dates[:1], (15, 30), (1, 15))
    assert steep < combined < flat and abs(combined - flat) < abs(combined - steep)


def test_missing_profiles_fail_explicitly():
    with pytest.raises(ValueError, match="No weeks"):
        lice_exposure_ratio(exponential_profile(), pd.to_datetime(["2030-01-07"]), (15, 30), (1, 15))


@pytest.mark.parametrize("share,eligible", [(0.27, 14), (0.19, 4), (0.5, 9), (0.0, 5), (1.0, 7)])
def test_kept_episodes_total_round_share_and_are_spread(share, eligible):
    kept = [n for n in range(1, eligible + 1) if keep_lice_episode(n, share)]
    assert len(kept) == math.floor(eligible * share + 0.5)
    if len(kept) > 1:
        gaps = np.diff(kept)
        assert gaps.max() - gaps.min() <= 1


def test_configuration_rules():
    StrategyConfig("s", "submerged", "preventlice", 15, 30, air_access_assumed=True, lice_exposure_power=0.5)
    with pytest.raises(ValueError, match="either"):
        StrategyConfig("s", "submerged", "preventlice", 15, 30, retained_episode_parity=1,
                       air_access_assumed=True, lice_exposure_power=0.5)
    with pytest.raises(ValueError, match="submerged"):
        StrategyConfig("c", "conventional", "preventlice", lice_exposure_power=0.5)
    with pytest.raises(ValueError, match="positive"):
        StrategyConfig("s", "submerged", "preventlice", 15, 30, air_access_assumed=True, lice_exposure_power=0)


def test_naveide_cycle_5_exposure_ratio():
    profile = pd.read_csv(ROOT / "tests/fixtures/naveide/site_11611_raw.csv", parse_dates=["date"])
    dates = pd.date_range("2022-09-05", "2023-12-04", freq="7D")
    ratio, weeks = lice_exposure_ratio(profile, dates, (15, 30), (1, 15))
    assert weeks == len(dates)
    assert 0.11 < ratio < 0.15
    assert 0.33 < ratio ** 0.5 < 0.39


def test_ratio_uses_observed_period_not_extension_weeks():
    from production_strategies.submerged import prepare
    profile = exponential_profile(weeks=2)
    late = exponential_profile(weeks=1, start="2023-01-16")
    late["meanCopDensity"] = 1.0  # flat profile: ratio 1 if (wrongly) included
    profile = pd.concat([profile, late])
    profile["meanTemp"] = 8.0
    dates = pd.date_range("2023-01-02", periods=3, freq="7D")
    # One eligible mechanical treatment so the audit records the ratio actually used.
    active = pd.DataFrame(dict(date=dates, temperature_celsius=8.0, intervention_count=[1, 0, 0],
                               intervention_methods=["mekanisk behandling", "", ""],
                               intervention_notes=["Omfang: hele lokaliteten", "", ""],
                               intervention_products="", intervention_action_types="",
                               beyond_observed_fallow=[False, False, True]))
    strategy = StrategyConfig("s", "submerged", "preventlice", 15, 19, air_access_assumed=True,
                              assume_reported_delousing_indication=True, lice_exposure_power=0.5)
    from aquaculture_model import ModelConfig
    _, audit = prepare(active, profile, strategy, ModelConfig())
    expected, _ = lice_exposure_ratio(profile, dates[:2], (15, 19), (1, 15))
    inflated, _ = lice_exposure_ratio(profile, dates, (15, 19), (1, 15))
    assert expected < inflated  # including the extension week would change R
    assert audit.lice_exposure_ratio.iloc[0] == pytest.approx(expected)
    assert audit.lice_profile_weeks.iloc[0] == 2
