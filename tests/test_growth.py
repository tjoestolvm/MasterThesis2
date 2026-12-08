"""Skretting SGR formula, units, fasting, recovery and the temperature flag."""
import math
import pytest
from aquaculture_model.config import ModelConfig
from aquaculture_model.growth import daily_growth_percent, potential_gain, growth_retention


def skretting(w, t):
    """The received code (growthMax), written out term by term."""
    lnw, t = math.log(w), t - 13
    return (0.44182 + 0.66751 * lnw + 0.070834 * t - 0.12285 * lnw ** 2 - 0.00759488 * t ** 2
            - 0.019954 * lnw * t + 0.00573185 * lnw ** 3 - 0.0011906 * t ** 3 + 0.00197481 * lnw ** 2 * t
            - 0.000110195 * lnw * t ** 2 - 0.000061776 * t ** 4 - 0.0000780042 * lnw ** 3 * t
            + 0.000105329 * lnw * t ** 3 + 0.0000630593 * lnw ** 2 * t ** 2 + 0.000000685125 * lnw * t ** 4
            + 0.00000237242 * lnw ** 2 * t ** 3 + 0.000000729985 * lnw ** 2 * t ** 4) ** 2 - 0.1


def test_formula_matches_received_code():
    c = ModelConfig()
    for w in (30, 200, 1000, 3000, 5000, 7000):
        for t in (1, 4, 8, 12, 13, 16, 20):
            assert daily_growth_percent(w, t, c) == pytest.approx(skretting(w, t), rel=1e-12)
    assert daily_growth_percent(1000, 13, c) == pytest.approx(1.0666, abs=1e-4)


def test_rates_positive_and_falling_with_weight_within_limits():
    c = ModelConfig()
    for t in range(1, 21):
        rates = [daily_growth_percent(w, t, c) for w in (200, 500, 1000, 2000, 4000, 6000)]
        assert min(rates) > 0
        # At 1 C the polynomial rises slightly above 4 kg (0.045 to 0.051 % per day at 6 kg).
        if t > 1:
            assert rates == sorted(rates, reverse=True)


def test_daily_log_compounding():
    c = ModelConfig()
    w = 150.
    for _ in range(7):
        w *= math.exp(skretting(w, 10) / 100)
    gain, flags = potential_gain(150, 10, c)
    assert gain == pytest.approx(w - 150)
    assert not flags["growth_temperature_outside_range"]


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


def test_temperature_outside_limits_is_held_and_flagged():
    c = ModelConfig()
    gain, flags = potential_gain(150, 22.5, c)
    assert gain == potential_gain(150, 20, c)[0]
    assert flags["growth_temperature_outside_range"]
    gain, flags = potential_gain(3000, -0.5, c)
    assert gain == potential_gain(3000, 1, c)[0] > 0
    assert flags["growth_temperature_outside_range"]
