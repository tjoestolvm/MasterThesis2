from __future__ import annotations

import math
import pandas as pd
from .config import ModelConfig
from .growth import weekly_growth_g
from .table_growth import fcr_at
from .mortality import baseline_weekly_mortality, treatment_mortality_probability, validate_treatment_mortality
from .treatments import treatment_events, aggregate_treatment_effect
from .constraints import validate_initial_conditions, constraint_status

def run_simulation(data: pd.DataFrame, cfg: ModelConfig, *, stop_at_harvest: bool = True,
    stop_at_constraint: bool = True, start_week_index: int = 0,
    initial_post_coverage: float = 0.0, initial_post_delta_tgc: float = 0.0,
    additional_fasting_days: float = 0.0,
) -> pd.DataFrame:
    """Replay weekly biology; validation disables both stopping rules.

    `date` remains the source week start for compatibility. `state_date`
    dates the resulting end state, seven days later. Constraint exceedances
    remain visible when continuing the diagnostic, unharvested trajectory.
    """
    if not isinstance(start_week_index, int) or start_week_index < 0:
        raise ValueError("Initial biological week must be a nonnegative integer")
    if not math.isfinite(additional_fasting_days) or not 0 <= additional_fasting_days <= 7:
        raise ValueError("Additional fasting must be between zero and seven days")
    validate_initial_conditions(cfg)
    validate_treatment_mortality(cfg)
    if data.empty:
        raise ValueError("Simulation data is empty.")

    weight_g = float(cfg.initial_weight_g)
    fish = float(cfg.initial_fish)
    post_effect_coverage = initial_post_coverage
    post_effect_delta_tgc = initial_post_delta_tgc
    rows: list[dict] = []

    for t, (_, obs) in enumerate(data.iterrows(), start=start_week_index):
        temp = obs["temperature_celsius"]
        if pd.isna(temp):
            raise ValueError(f"Missing temperature at {obs['date']:%Y-%m-%d}")

        start_weight_g = weight_g
        start_fish = fish

        events = treatment_events(obs, cfg)
        treatment = aggregate_treatment_effect(events, cfg)
        potential_gain_g, actual_gain_g = weekly_growth_g(
            start_weight_g, temp, cfg, post_effect_coverage,
            post_effect_delta_tgc, treatment["coverage"], treatment["fasting_days"], additional_fasting_days,
        )
        weight_g = start_weight_g + actual_gain_g

        # Both losses occur after growth; feed retains the start-fish convention.
        base_mort = baseline_weekly_mortality(t, cfg)
        fish_after_base = start_fish * (1.0 - base_mort)
        treatment_mort = treatment_mortality_probability(events, cfg)
        fish = fish_after_base * (1.0 - treatment_mort)

        biomass_kg = fish * weight_g / 1000.0
        biomass_growth_kg = start_fish * actual_gain_g / 1000.0
        feed_kg = max(0.0, fcr_at((start_weight_g + weight_g) / 2, cfg) * biomass_growth_kg)

        status = constraint_status(fish, weight_g, cfg)
        pre_status = constraint_status(start_fish, weight_g, cfg)

        rows.append(
            {
                "week_index": t,
                "date": obs["date"],
                "state_date": obs["date"] + pd.Timedelta(days=7),
                "temperature_c": float(temp),
                "temperature_observed": bool(obs.get("temperature_observed", True)),
                "temperature_effective_c": min(float(temp), cfg.temperature_cap_c),
                "weight_start_g": start_weight_g,
                "potential_gain_g": potential_gain_g,
                "actual_gain_g": actual_gain_g,
                "weight_end_g": weight_g,
                "fish_start": start_fish,
                "baseline_mortality_rate": base_mort,
                "treatment_mortality_rate": treatment_mort,
                "fish_end": fish,
                "baseline_deaths": start_fish * base_mort,
                "treatment_deaths": fish_after_base * treatment_mort,
                # Events whose method or product was not resolved; counted as mechanical.
                "treatment_mortality_unresolved_event_count": sum(bool(e.get("assumed_mechanical")) for e in events),
                "treatment_mortality_unresolved_reasons": " | ".join(sorted({e["mortality_unresolved_reason"] for e in events if e["mortality_unresolved_reason"]})),
                "treatment_mortality_categories": " | ".join(e["mortality_category"] for e in events),
                "treatment_overlap_ambiguous": len(events) > 1,
                "treatment_zero_or_unknown_coverage_event_count": sum(e["coverage"] == 0 for e in events),
                "treatment_assumed_coverage_event_count": sum(bool(e.get("assumed_coverage")) for e in events),
                "biomass_before_mortality_kg": start_fish * weight_g / 1000.0,
                "pre_mortality_mab_ok": pre_status["mab_ok"],
                "pre_mortality_density_ok": pre_status["density_ok"],
                "biomass_end_kg": biomass_kg,
                "biomass_end_t": biomass_kg / 1000.0,
                "biomass_growth_kg": biomass_growth_kg,
                "feed_kg": feed_kg,
                "fish_per_cage": status["fish_per_cage"],
                "density_kg_m3": status["density_kg_m3"],
                "treatment_count": len(events),
                "treatment_methods": treatment["methods"],
                "treatment_coverage": treatment["coverage"],
                "fasting_days": treatment["fasting_days"],
                "post_effect_from_previous_week_coverage": post_effect_coverage,
                "post_effect_from_previous_week_delta_tgc": post_effect_delta_tgc,
                "fish_count_ok": status["fish_count_ok"],
                "density_ok": status["density_ok"],
                "mab_ok": status["mab_ok"],
                "harvest_reached": status["harvest_reached"],
            }
        )

        if cfg.growth_engine == "skretting_table":
            from .table_growth import weekly_table_growth
            _, audit = weekly_table_growth(start_weight_g, temp, cfg)
            rows[-1].update(audit, growth_engine=cfg.growth_engine)

        # Current treatment affects next week's TGC.
        post_effect_coverage = treatment["coverage"]
        post_effect_delta_tgc = treatment["post_delta_tgc"]

        # Stop at first binding event. MAB is a hard constraint; 5 kg is harvest trigger.
        violated = not all(status[key] for key in ("fish_count_ok", "density_ok", "mab_ok"))
        if (stop_at_constraint and violated) or (stop_at_harvest and status["harvest_reached"]):
            break

    result = pd.DataFrame(rows)
    if result.empty:
        raise RuntimeError("Simulation produced no rows.")
    return result
