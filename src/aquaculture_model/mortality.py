from __future__ import annotations

import math
from .config import ModelConfig


def validate_treatment_mortality(cfg: ModelConfig) -> None:
    if not math.isfinite(cfg.treatment_mortality_days) or cfg.treatment_mortality_days <= 0:
        raise ValueError("Treatment mortality duration must be finite and positive")
    for method in ("thermal", "mechanical", "hydrogen_peroxide", "freshwater", "medicinal", "feed",
                   "nonmedicinal_average", "national_average"):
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
        if event["mortality_category"] == "unresolved":
            p = 0.0
        else:
            rate = getattr(cfg, f"mortality_daily_{event['mortality_category']}")
            p = -math.expm1(-cfg.treatment_mortality_days * rate)
        probabilities.append(q * p)
    return max(probabilities, default=0.0)

def baseline_weekly_mortality(week_index: int, cfg: ModelConfig) -> float:
    """
    Return weekly background mortality probability.

    Constant weekly risk, calibrated so that the loss over the reference horizon
    (cfg.mortality_reference_weeks) equals cfg.baseline_cycle_mortality. The
    rate is the same in every week, including weeks beyond the horizon.
    """
    H = int(cfg.mortality_reference_weeks)
    target_survival = 1.0 - cfg.baseline_cycle_mortality
    return 1.0 - target_survival ** (1.0 / H)
