"""One cohort in two stages: a semi-closed nursery, then grow-out in open or submerged cages."""
from dataclasses import dataclass, replace
import json
import numpy as np
import pandas as pd
from aquaculture_model.cohort import run_cohort, summarise
from aquaculture_model.treatments import clear_treatments
from . import conventional, semi_closed, submerged
from .base import StrategyConfig


@dataclass(frozen=True)
class StagedStrategyConfig:
    scenario_id: str
    nursery: StrategyConfig
    growout: StrategyConfig
    transfer_weight_g: float = 1000.
    transfer_fasting_days: float = 3.
    technology: str = "staged"

    def __post_init__(self):
        if self.nursery.technology != "semi_closed" or self.growout.technology not in {"conventional", "submerged"}:
            raise ValueError("A staged strategy is a semi-closed nursery, then conventional or submerged grow-out")

    def stage_configs(self, shared):
        """Each stage as its own strategy; the grow-out receives the fish in all its cages (no split)."""
        growout = self.growout.model_config(shared)
        return dict(nursery=self.nursery.model_config(shared),
                    growout=replace(growout, stocked_cages=growout.cages))


def load_staged_strategies(path, strategies):
    """Staged strategies from a JSON list; nursery and grow-out refer to scenario IDs in `strategies`."""
    lookup = {s.scenario_id: s for s in strategies}
    staged = []
    for settings in json.loads(path.read_text(encoding="utf-8")):
        settings = dict(settings)
        nursery = lookup[settings.pop("nursery_scenario_id")]
        growout = lookup[settings.pop("growout_scenario_id")]
        staged.append(StagedStrategyConfig(nursery=nursery, growout=growout, **settings))
    return staged


def prepare(active, profile, strategy, cfg):
    """Both stages' inputs over the whole period: ((nursery, growout), grow-out lice exposure).

    The grow-out's lice exposure R is computed over the whole observed cycle, as the transfer
    week is known only after the run.
    """
    nursery, _ = semi_closed.prepare(active, profile, strategy.nursery, cfg)
    growout_module = submerged if strategy.growout.technology == "submerged" else conventional
    growout, exposure = growout_module.prepare(active, profile, strategy.growout, cfg)
    return (nursery, growout), exposure


def run(prepared, strategy, cfg):
    """Nursery until transfer, then grow-out to harvest; returns weekly results and a summary.

    The fish are transferred in the first week whose fasting-adjusted mean weight reaches the
    transfer weight: the nursery 'harvests' the cohort into the well-boat, with transfer fasting
    for all fish and no added mortality. The fish go straight into all grow-out cages. The
    nursery has no treatments, so no treatment effect carries over into the grow-out.
    """
    nursery_data, growout_data = prepared
    if not cfg.initial_weight_g < strategy.transfer_weight_g < cfg.harvest_weight_g:
        raise ValueError("Transfer target must be above initial weight and below harvest target")
    configs = strategy.stage_configs(cfg)
    nursery_cfg = replace(configs["nursery"], harvest_weight_g=strategy.transfer_weight_g,
                          harvest_fasting_degree_days=None, harvest_fasting_days=strategy.transfer_fasting_days)
    nursery, status = run_cohort(nursery_data, nursery_cfg)
    nursery["stage"] = "nursery"
    frames, transferred = [nursery], status == "harvested"
    if transferred:
        # The 'harvest' is the transfer: the fish stay in the cohort and are moved by well-boat.
        last = nursery.index[-1]
        fish, kg = nursery.at[last, "harvested_fish"], nursery.at[last, "harvested_biomass_kg"]
        nursery.loc[last, ["moved_fish", "moved_biomass_kg", "fish_end", "biomass_end_kg", "harvested_fish",
                           "harvested_biomass_kg", "operation_fasting_days", "occupied_cages"]] = [
            fish, kg, fish, kg, 0.0, 0.0, strategy.transfer_fasting_days, nursery_cfg.cages]
        status = "target_not_reached_within_input"
        tail = growout_data.iloc[len(nursery):].copy()
        quarantined = lice_free_weeks(tail, cfg) & tail.intervention_count.gt(0)
        clear_treatments(tail, tail.index[quarantined])
        if not tail.empty:
            growout_cfg = replace(configs["growout"], initial_fish=fish,
                                  initial_weight_g=nursery.at[last, "weight_end_g"])
            growout, status = run_cohort(tail, growout_cfg)
            frames.append(growout.assign(stage="growout"))
    result = pd.concat(frames, ignore_index=True)
    summary = summarise(result, cfg.initial_fish, status)
    summary["transfer_date"] = nursery.state_date.iloc[-1] if transferred else pd.NaT
    summary["transfer_weight_kg"] = nursery.weight_end_g.iloc[-1] / 1000 if transferred else float("nan")
    summary["nursery_weeks"] = len(nursery)
    summary["growout_weeks"] = len(result) - len(nursery)
    summary["treatment_weeks_quarantined"] = int(quarantined.sum()) if transferred else 0
    return result, summary


def louse_generations(temperature, cfg):
    """Louse generations per week at weekly temperature T: r(T) x 7 / stages, with the female molt rate
    r(T) = b T^2 + c T + d stages per day (Hamre et al. 2019; ModelConfig)."""
    t = np.asarray(temperature, dtype=float)
    rate = cfg.lice_molt_rate_b * t ** 2 + cfg.lice_molt_rate_c * t + cfg.lice_molt_rate_d  # stages per day
    return rate * 7 / cfg.lice_stages_to_adult


def lice_free_weeks(growout, cfg):
    """Grow-out weeks (from the transfer) that end before the transferred, lice-free fish can carry
    adult female lice: the cohort accumulates louse_generations per week at its depth temperature, and
    a week is lice-free while the total at its end is below transfer_lice_free_generations."""
    generations = np.cumsum(louse_generations(growout.temperature_celsius, cfg))
    return pd.Series(generations < cfg.transfer_lice_free_generations, index=growout.index)
