from __future__ import annotations

from .config import ModelConfig

def constraint_status(fish: float, weight_g: float, cfg: ModelConfig) -> dict:
    """Evaluate the unharvested state, assuming equal allocation to cages."""
    biomass = fish * weight_g / 1000.0
    fish_per_cage = fish / cfg.cages
    density = (biomass / cfg.cages) / cfg.cage_volume_m3
    return {
        "fish_per_cage": fish_per_cage,
        "density_kg_m3": density,
        "fish_count_ok": fish_per_cage <= cfg.max_fish_per_cage + cfg.constraint_tolerance,
        "density_ok": density <= cfg.max_density_kg_m3 + cfg.constraint_tolerance,
        "mab_ok": biomass <= cfg.site_mab_kg + cfg.constraint_tolerance,
        "harvest_reached": weight_g >= cfg.harvest_weight_g,
    }

def validate_initial_conditions(cfg: ModelConfig) -> None:
    """Check the stocked cages: fish per cage, density and site MAB."""
    if not 1 <= cfg.stocked_cages <= cfg.cages:
        raise ValueError("Stocked cages must be between one and the number of cages.")
    fish_per_cage = cfg.initial_fish / cfg.stocked_cages
    if fish_per_cage > cfg.max_fish_per_cage:
        raise ValueError(
            f"Initial fish per cage ({fish_per_cage:,.0f}) exceeds "
            f"limit ({cfg.max_fish_per_cage:,})."
        )

    initial_biomass_kg = cfg.initial_fish * cfg.initial_weight_g / 1000.0
    initial_density = initial_biomass_kg / cfg.stocked_cages / cfg.cage_volume_m3
    if initial_density > cfg.max_density_kg_m3:
        raise ValueError("Initial cage density exceeds configured density limit.")
    if initial_biomass_kg > cfg.site_mab_kg:
        raise ValueError("Initial biomass exceeds site MAB.")
