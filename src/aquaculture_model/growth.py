"""Growth: Skretting's growth model, fasting, and the growth loss in the week after a treatment.

Potential growth is Skretting's specific growth rate (SGR, % per day) as a polynomial in ln(weight)
and temperature (data/growth/skretting_sgr_formula.json; code received from Skretting, December 2026).
The formula is used between the configured temperature limits; outside them the nearest limit is
used and the week is flagged.
"""
from functools import lru_cache
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=4)
def load_growth_formula(path):
    """(temperature offset, value subtracted after squaring, terms as (coefficient, ln W power, T power))."""
    path = Path(path) if Path(path).is_absolute() else ROOT / path
    spec = json.loads(path.read_text(encoding="utf-8"))
    terms = tuple((t["coefficient"], t["ln_weight_power"], t["temperature_power"]) for t in spec["terms"])
    return spec["temperature_offset_c"], spec["subtract_after_square"], terms


def daily_growth_percent(weight_g, temperature_c, cfg):
    """Skretting SGR (% per day) at a weight (g) and temperature (C), the temperature held within the limits."""
    offset, subtract, terms = load_growth_formula(cfg.growth_formula_path)
    lnw = math.log(weight_g)
    t = min(max(temperature_c, cfg.growth_temperature_min_c), cfg.growth_temperature_max_c) - offset
    return sum(c * lnw ** i * t ** j for c, i, j in terms) ** 2 - subtract


def potential_gain(weight_g, temperature_c, cfg):
    """Gain over a week (seven daily SGR steps at the weekly temperature) and the temperature flag."""
    w = float(weight_g)
    for _ in range(7):
        w *= 1.0 + daily_growth_percent(w, temperature_c, cfg) / 100  # daily compound rate (Skretting's definition)
    outside = not cfg.growth_temperature_min_c <= temperature_c <= cfg.growth_temperature_max_c
    return w - weight_g, dict(growth_temperature_outside_range=outside)


def recovery_loss_share(post_delta_tgc, cfg):
    """Share of a week's growth lost by treated fish in the week after a treatment.

    Walde et al. (2023, Table 2) report the loss as a TGC change; relative to their baseline
    TGC (2.8) it is a share of growth: 0.956 / 2.8 = 34% for thermal treatment.
    """
    return min(1.0, max(0.0, -post_delta_tgc / cfg.tgc_base))


def growth_retention(cfg, post_coverage=0., post_delta_tgc=0., coverage=0., fasting_days=0., operation_fasting_days=0.):
    """Share of the potential gain the cohort achieves in a week.

    The treated share `coverage` fasts `fasting_days` of the seven days. Fasting for an operation
    (splitting, transfer, harvest) applies to all fish; treated fish then fast the longer of the two,
    as the days of a treatment within the week are unknown. The share treated in the previous week
    loses the recovery share of its growth.
    """
    recovery = 1.0 - post_coverage * recovery_loss_share(post_delta_tgc, cfg)
    h = operation_fasting_days
    feeding = (1.0 - coverage) * max(0.0, 1.0 - h / 7) + coverage * max(0.0, 1.0 - max(fasting_days, h) / 7)
    return recovery * feeding
