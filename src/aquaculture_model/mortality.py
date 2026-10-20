from __future__ import annotations

import numpy as np
import math
from .config import ModelConfig


def validate_treatment_mortality(cfg: ModelConfig) -> None:
    if cfg.treatment_mortality_mode not in {"legacy", "method_specific"}:
        raise ValueError("Unknown treatment_mortality_mode")
    if not math.isfinite(cfg.treatment_mortality_rate) or not 0 <= cfg.treatment_mortality_rate <= 1:
        raise ValueError("Legacy treatment mortality probability must be in [0, 1]")
    if cfg.treatment_mortality_mode == "method_specific" and cfg.treatment_mortality_rate != 0:
        raise ValueError("Cannot combine legacy and method-specific treatment mortality")
    if not math.isfinite(cfg.treatment_mortality_days) or cfg.treatment_mortality_days <= 0:
        raise ValueError("Treatment mortality duration must be finite and positive")
    for method in ("thermal", "mechanical", "hydrogen_peroxide", "freshwater", "medicinal", "feed"):
        rate = getattr(cfg, f"mortality_daily_{method}")
        if not math.isfinite(rate) or rate < 0:
            raise ValueError(f"Invalid excess daily mortality rate for {method}")


def treatment_mortality_probability(events: list[dict], cfg: ModelConfig) -> float:
    """Conditional site loss after baseline deaths; unknown effects are flagged
    by the parser and omitted, not interpreted as evidence of no mortality.
    Max pairs each event's own coverage and risk; no cross-event mixing.
    """
    validate_treatment_mortality(cfg)
    if cfg.overlap_policy != "max":
        raise NotImplementedError("Only overlap_policy='max' is implemented")
    probabilities = []
    for event in events:
        q = event["coverage"]
        if not math.isfinite(q) or not 0 <= q <= 1:
            raise ValueError("Treatment coverage must be in [0, 1]")
        if cfg.treatment_mortality_mode == "legacy":
            p = cfg.treatment_mortality_rate
        elif event["mortality_category"] == "unresolved":
            p = 0.0
        else:
            rate = getattr(cfg, f"mortality_daily_{event['mortality_category']}")
            p = -math.expm1(-cfg.treatment_mortality_days * rate)
        probabilities.append(q * p)
    return max(probabilities, default=0.0)

def baseline_weekly_mortality(
    week_index: int, cfg: ModelConfig, horizon_weeks: int | None = None
) -> float:
    """
    Return weekly background mortality probability.

    The total reference-horizon mortality is calibrated to
    cfg.baseline_cycle_mortality. 'smooth_u' is a transparent placeholder
    shape: elevated immediately after sea transfer, lower mid-cycle, then
    gradually increasing late in the cycle. Shape is NOT claimed to be a
    literature-estimated Naveide curve and should be sensitivity-tested.
    """
    H = int(horizon_weeks or cfg.mortality_reference_weeks)
    target_survival = 1.0 - cfg.baseline_cycle_mortality

    if cfg.mortality_profile == "constant":
        return 1.0 - target_survival ** (1.0 / H)

    if cfg.mortality_profile != "smooth_u":
        raise ValueError(f"Unknown mortality_profile={cfg.mortality_profile}")

    weeks = np.arange(H, dtype=float)
    # Dimensionless shape only. Early-transfer risk decays; late-cycle risk rises.
    shape = (
        cfg.mortality_shape_floor
        + cfg.mortality_early_amplitude * np.exp(-weeks / cfg.mortality_early_decay_weeks)
        + cfg.mortality_late_amplitude / (1.0 + np.exp(-(weeks - cfg.mortality_late_midpoint_weeks) / cfg.mortality_late_scale_weeks))
    )

    # Find scale s such that product(1 - s*shape) = target survival.
    lo, hi = 0.0, min(cfg.mortality_scale_upper_bound / shape.max(), cfg.mortality_probability_ceiling / shape.max())
    for _ in range(cfg.mortality_calibration_iterations):
        mid = (lo + hi) / 2.0
        survival = np.prod(1.0 - mid * shape)
        if survival > target_survival:
            lo = mid
        else:
            hi = mid
    scale = (lo + hi) / 2.0

    # Beyond reference horizon, use the end-of-horizon weekly hazard.
    idx = min(max(int(week_index), 0), H - 1)
    return float(scale * shape[idx])
