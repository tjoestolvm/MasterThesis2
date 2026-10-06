from __future__ import annotations

from .config import ModelConfig


def tgc_weight_next(
    weight_g: float, temperature_c: float, tgc: float, temperature_cap_c: float
) -> float:
    """Legacy TGC reference used ONLY to convert treatment recovery losses."""
    temp_eff = min(float(temperature_c), float(temperature_cap_c))
    # Avoid a cube-root round-trip loss when growth is exactly zero. Such a
    # loss could turn an exact harvest-threshold equality into a false negative.
    if temp_eff == 0.0 or tgc == 0.0:
        return float(weight_g)
    return float(
        (weight_g ** (1.0 / 3.0) + tgc * temp_eff * 7.0 / 1000.0) ** 3
    )


def weekly_growth_g(weight_g, temperature_c, cfg: ModelConfig,
                    post_coverage=0.0, post_delta_tgc=0.0,
                    coverage=0.0, fasting_days=0.0, additional_fasting_days=0.0):
    """Return table potential and treated gain, preserving the weekly operation order."""
    potential_next = tgc_weight_next(weight_g, temperature_c, cfg.tgc_base, cfg.temperature_cap_c)
    potential_gain = potential_next - weight_g
    if post_coverage > 0.0 and post_delta_tgc < 0.0:
        post_tgc = max(0.0, cfg.tgc_base + post_delta_tgc)
        post_next = tgc_weight_next(weight_g, temperature_c, post_tgc, cfg.temperature_cap_c)
        post_gain = post_next - weight_g
        gain_after_post = (1.0 - post_coverage) * potential_gain + post_coverage * post_gain
    else:
        gain_after_post = potential_gain
    if cfg.growth_engine == "skretting_table":
        from .table_growth import weekly_table_growth
        # Carry over the original engine's relative recovery loss at identical
        # weight/temperature. This mapping is a scenario assumption, not a new
        # empirical Skretting treatment coefficient.
        recovery_retention = gain_after_post / potential_gain if potential_gain > 0 else 1.0
        potential_gain, _ = weekly_table_growth(weight_g, temperature_c, cfg)
        gain_after_post = potential_gain * recovery_retention
    else:
        raise ValueError(f"Unknown growth_engine={cfg.growth_engine}")
    fasting_retention = max(0.0, 1.0 - fasting_days / 7.0)
    growth_retention = (1.0 - coverage) + coverage * fasting_retention
    if additional_fasting_days > 0:
        # Extra operation fasting affects the whole cohort. Unknown daily
        # treatment dates imply maximal overlap on the treated fraction.
        h = additional_fasting_days
        growth_retention = ((1.0 - coverage) * max(0.0, 1.0 - h / 7.0)
                            + coverage * max(0.0, 1.0 - max(fasting_days, h) / 7.0))
    return potential_gain, gain_after_post * growth_retention
