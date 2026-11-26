"""Growth: the Skretting (2012) table, fasting, and the growth loss in the week after a treatment.

Table rates are daily percentage weight increments (reproduced by Havbrukslare, NMBU), bilinearly
interpolated in weight and temperature. Outside the table the nearest edge is used, and the
week is flagged.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=4)
def load_growth_table(path):
    """(weights in g, temperatures 1-20 C, daily growth % with one row per weight)."""
    path = Path(path) if Path(path).is_absolute() else ROOT / path
    table = np.genfromtxt(path, delimiter=",", names=True)
    rates = np.column_stack([table[f"sgr_{t}c_percent_day"] for t in range(1, 21)])
    return table["weight_g"], np.arange(1., 21.), rates


def daily_growth_percent(weight_g, temperature_c, cfg):
    """Daily growth (% per day) from the growth table, interpolated in weight and temperature (edges outside)."""
    weights, temps, rates = load_growth_table(cfg.growth_table_path)
    i = min(max(int(np.searchsorted(weights, weight_g, side="right")) - 1, 0), len(weights) - 2)
    f = min(max((weight_g - weights[i]) / (weights[i + 1] - weights[i]), 0.), 1.)
    return float(np.interp(temperature_c, temps, rates[i] * (1 - f) + rates[i + 1] * f))


def potential_gain(weight_g, temperature_c, cfg):
    """Table gain over a week (seven daily updates at the weekly temperature) and boundary flags."""
    weights, temps, _ = load_growth_table(cfg.growth_table_path)
    w, outside = float(weight_g), False
    for _ in range(7):
        outside |= not weights[0] <= w <= weights[-1]
        w *= 1 + daily_growth_percent(w, temperature_c, cfg) / 100
    return w - weight_g, dict(growth_weight_outside_table=outside,
                              growth_temperature_outside_table=not temps[0] <= temperature_c <= temps[-1])


def recovery_loss_share(post_delta_tgc, cfg):
    """Share of a week's growth lost by treated fish in the week after a treatment.

    Walde et al. (2023, Table 2) report the loss as a TGC change; relative to their baseline
    TGC (2.8) it is a share of growth: 0.956 / 2.8 = 34% for thermal treatment.
    """
    return min(1.0, max(0.0, -post_delta_tgc / cfg.tgc_base))


def growth_retention(cfg, post_coverage=0., post_delta_tgc=0., coverage=0., fasting_days=0., operation_fasting_days=0.):
    """Share of the table's potential gain the cohort achieves in a week.

    The treated share `coverage` fasts `fasting_days` of the seven days. Fasting for an operation
    (splitting, transfer, harvest) applies to all fish; treated fish then fast the longer of the two,
    as the days of a treatment within the week are unknown. The share treated in the previous week
    loses the recovery share of its growth.
    """
    recovery = 1.0 - post_coverage * recovery_loss_share(post_delta_tgc, cfg)
    h = operation_fasting_days
    feeding = (1.0 - coverage) * max(0.0, 1.0 - h / 7) + coverage * max(0.0, 1.0 - max(fasting_days, h) / 7)
    return recovery * feeding
