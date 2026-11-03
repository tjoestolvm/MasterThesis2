from __future__ import annotations

from .config import ModelConfig


def recovery_loss_share(post_delta_tgc, cfg: ModelConfig) -> float:
    """Share of the week's growth lost by treated fish in the week after a treatment.

    Walde et al. (2023, Table 2) report the loss as a TGC change; relative to their baseline
    TGC (2.8) it is a share of growth: 0.956 / 2.8 = 34% for thermal treatment.
    """
    return min(1.0, max(0.0, -post_delta_tgc / cfg.tgc_base))


def weekly_growth_g(weight_g, temperature_c, cfg: ModelConfig,
                    post_coverage=0.0, post_delta_tgc=0.0,
                    coverage=0.0, fasting_days=0.0, additional_fasting_days=0.0):
    """Return table potential and treated gain, preserving the weekly operation order."""
    if cfg.growth_engine != "skretting_table":
        raise ValueError(f"Unknown growth_engine={cfg.growth_engine}")
    from .table_growth import weekly_table_growth
    potential_gain, _ = weekly_table_growth(weight_g, temperature_c, cfg)
    # Treated share of the cohort loses a fixed share of growth in the week after treatment
    recovery_retention = 1.0 - post_coverage * recovery_loss_share(post_delta_tgc, cfg)
    gain_after_post = potential_gain * recovery_retention
    fasting_retention = max(0.0, 1.0 - fasting_days / 7.0)
    growth_retention = (1.0 - coverage) + coverage * fasting_retention
    if additional_fasting_days > 0:
        # Fasting for an operation (splitting, transfer, harvest) affects the whole cohort.
        # Unknown daily treatment dates imply maximal overlap on the treated fraction.
        h = additional_fasting_days
        growth_retention = ((1.0 - coverage) * max(0.0, 1.0 - h / 7.0)
                            + coverage * max(0.0, 1.0 - max(fasting_days, h) / 7.0))
    return potential_gain, gain_after_post * growth_retention
