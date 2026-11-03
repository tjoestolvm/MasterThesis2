"""Numerical table lookup, units, fasting, recovery and boundary flags."""
import math
import pytest
from aquaculture_model.config import ModelConfig
from aquaculture_model.growth import load_growth_table, daily_growth_percent, potential_gain, growth_retention


def test_source_grid_and_exact_cells():
    c = ModelConfig()
    _, _, rates = load_growth_table(c.growth_table_path)
    assert rates.shape == (34, 20)
    assert daily_growth_percent(150, 10, c) == pytest.approx(1.715)
    assert daily_growth_percent(1000, 13, c) == 1.14
    assert daily_growth_percent(5250, 20, c) == .36
    assert daily_growth_percent(100, 20, c) < daily_growth_percent(100, 16, c)


def test_linear_interpolation_in_both_dimensions():
    c = ModelConfig()
    assert daily_growth_percent(175, 10.5, c) == pytest.approx((.25 * (1.79 + 1.95) + .75 * (1.64 + 1.77)) / 2)


def test_daily_percentage_compounding_units_and_weight_updates():
    c = ModelConfig()
    w = 150.
    for _ in range(7):
        # At 10 C the first weight segment is exactly linear from 100 to 200 g.
        r = 1.79 + (w - 100) / 100 * (1.64 - 1.79)
        w *= 1 + r / 100
    gain, flags = potential_gain(150, 10, c)
    assert gain == pytest.approx(w - 150)
    assert gain != pytest.approx(150 * math.expm1(7 * 1.71 / 100))
    assert not flags["growth_weight_outside_table"]


def test_recovery_loss_share_and_fasting():
    c = ModelConfig()
    # Untreated half fasts the 3 operation days; the treated half the longer of 4 and 3 days.
    retention = growth_retention(c, post_coverage=.4, post_delta_tgc=-.415, coverage=.5, fasting_days=4,
                                 operation_fasting_days=3)
    assert retention == pytest.approx((1 - .4 * .415 / c.tgc_base) * (.5 * (1 - 3 / 7) + .5 * (1 - 4 / 7)))
    # Fasting is not added up: treatment fasting of 5 days and an operation of 4 days give 5 days.
    assert growth_retention(c, coverage=1, fasting_days=5, operation_fasting_days=4) == pytest.approx(2 / 7)
    assert growth_retention(c, operation_fasting_days=7) == 0
    assert growth_retention(c, post_coverage=1, post_delta_tgc=-10) == 0  # loss share capped at 1
    assert growth_retention(c) == 1


def test_outside_table_is_clamped_and_flagged():
    c = ModelConfig()
    gain, flags = potential_gain(150, 20.6, c)
    assert gain == potential_gain(150, 20, c)[0]
    assert flags["growth_temperature_outside_table"]
    _, flags = potential_gain(5249, 13, c)
    assert flags["growth_weight_outside_table"]
