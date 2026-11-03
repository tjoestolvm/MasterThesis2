"""Background mortality and treatment mortality."""
import math


def baseline_weekly_mortality(cfg):
    """Constant weekly risk giving cfg.baseline_cycle_mortality over cfg.mortality_reference_weeks."""
    return 1.0 - (1.0 - cfg.baseline_cycle_mortality) ** (1.0 / cfg.mortality_reference_weeks)


def treatment_mortality_probability(events, cfg):
    """Share of the fish dying from the week's treatments, after background deaths.

    Each event loses coverage x (seven-day excess mortality of its category); with several
    events in a week the largest loss applies. Unresolved records add none.
    """
    losses = [e["coverage"] * -math.expm1(-cfg.treatment_mortality_days * getattr(cfg, f"mortality_daily_{e['category']}"))
              for e in events if e["category"] != "unresolved"]
    return max(losses, default=0.0)
