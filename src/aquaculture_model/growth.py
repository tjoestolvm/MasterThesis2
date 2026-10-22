from __future__ import annotations

from .config import ModelConfig


def tgc_weight_next(
    weight_g: float, temperature_c: float, tgc: float, temperature_cap_c: float
) -> float:
    """Legacy TGC growth curve; no longer used by the growth engine (kept for tests and the
    archived Naveide model). Treatment recovery uses recovery_rate_factor since 2026-10-21."""
    temp_eff = min(float(temperature_c), float(temperature_cap_c))
    # Avoid a cube-root round-trip loss when growth is exactly zero. Such a
    # loss could turn an exact harvest-threshold equality into a false negative.
    if temp_eff == 0.0 or tgc == 0.0:
        return float(weight_g)
    return float(
        (weight_g ** (1.0 / 3.0) + tgc * temp_eff * 7.0 / 1000.0) ** 3
    )


def recovery_rate_factor(post_delta_tgc, cfg: ModelConfig) -> float:
    """Share of the Skretting daily rate kept in the week after a treatment.

    User decision 2026-10-21: Walde et al.'s (2022) one-week TGC reduction is applied as a
    fixed relative reduction of the table rate, (tgc_base + delta) / tgc_base, e.g. thermal
    (2.5 - 0.415) / 2.5 = 0.834. Before, the same ratio came from the TGC formula at the fish's
    weight and capped temperature (0.828-0.833 for thermal); results differ by < 0.01 kr/kg.
    """
    if post_delta_tgc >= 0.0 or cfg.tgc_base <= 0.0:
        return 1.0
    return max(0.0, cfg.tgc_base + post_delta_tgc) / cfg.tgc_base


def weekly_growth_g(weight_g, temperature_c, cfg: ModelConfig,
                    post_coverage=0.0, post_delta_tgc=0.0,
                    coverage=0.0, fasting_days=0.0, additional_fasting_days=0.0):
    """Return table potential and treated gain, preserving the weekly operation order."""
    if cfg.growth_engine != "skretting_table":
        raise ValueError(f"Unknown growth_engine={cfg.growth_engine}")
    from .table_growth import weekly_table_growth
    potential_gain, _ = weekly_table_growth(weight_g, temperature_c, cfg)
    if post_coverage > 0.0 and post_delta_tgc < 0.0:
        # The treated share grows at the reduced daily rate for the seven days.
        post_gain, _ = weekly_table_growth(weight_g, temperature_c, cfg,
                                           rate_factor=recovery_rate_factor(post_delta_tgc, cfg))
        gain_after_post = (1.0 - post_coverage) * potential_gain + post_coverage * post_gain
    else:
        gain_after_post = potential_gain
    fasting_retention = max(0.0, 1.0 - fasting_days / 7.0)
    growth_retention = (1.0 - coverage) + coverage * fasting_retention
    if additional_fasting_days > 0:
        # Extra operation fasting affects the whole cohort. Unknown daily
        # treatment dates imply maximal overlap on the treated fraction.
        h = additional_fasting_days
        growth_retention = ((1.0 - coverage) * max(0.0, 1.0 - h / 7.0)
                            + coverage * max(0.0, 1.0 - max(fasting_days, h) / 7.0))
    return potential_gain, gain_after_post * growth_retention
