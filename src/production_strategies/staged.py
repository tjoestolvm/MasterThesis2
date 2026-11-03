"""One cohort in two stages: a semi-closed nursery, then grow-out in open or submerged cages."""
from dataclasses import dataclass, replace
import json
import math
import pandas as pd
from aquaculture_model.biology import run_simulation
from aquaculture_model.cage_harvest import run_cage_harvest
from aquaculture_model.treatments import treatment_events, aggregate_treatment_effect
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
        if not math.isfinite(self.transfer_weight_g) or self.transfer_weight_g <= 0:
            raise ValueError("Transfer weight must be positive and finite")
        if not math.isfinite(self.transfer_fasting_days) or not 0 <= self.transfer_fasting_days <= 7:
            raise ValueError("Transfer fasting must be between zero and seven days")

    def stage_configs(self, shared):
        """Each stage as its own strategy; the grow-out receives the fish in all its cages (no split)."""
        growout = self.growout.model_config(shared)
        return dict(nursery=self.nursery.model_config(shared),
                    growout=replace(growout, stocked_cages=growout.cages))

    def model_config(self, shared):
        return self.stage_configs(shared)["growout"]

    @property
    def depth_min_m(self):
        return float("nan")  # exposure changes by stage

    @property
    def depth_max_m(self):
        return float("nan")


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
    """Both stages' inputs over the whole period; returns ((nursery, growout), (audits), exposure)."""
    configs = strategy.stage_configs(cfg)
    nursery, nursery_audit, _ = semi_closed.prepare(active, profile, strategy.nursery, configs["nursery"])
    if strategy.growout.technology == "submerged":
        growout, growout_audit, exposure = submerged.prepare(active, profile, strategy.growout, configs["growout"])
    else:
        growout, growout_audit, exposure = conventional.prepare(active, profile, strategy.growout), pd.DataFrame(), {}
    return ((nursery.reset_index(drop=True), growout.reset_index(drop=True)),
            (nursery_audit, growout_audit), exposure)


def stage_audit(audits, result):
    """Treatment-week audit of the stage that held the fish in each week."""
    nursery_dates = result.loc[result.stage.eq("nursery"), "date"]
    parts = [audit.loc[audit.date.isin(nursery_dates) == (stage == "nursery")].assign(stage=stage)
             for stage, audit in zip(("nursery", "growout"), audits) if not audit.empty]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def run(prepared, strategy, cfg):
    """Nursery until transfer, then grow-out to harvest; returns weekly results and a summary.

    The fish are transferred in the first week whose fasting-adjusted mean weight reaches the
    transfer weight: the nursery 'harvests' the cohort into the well-boat, with transfer fasting
    for all fish and no added mortality. The fish go straight into all grow-out cages.
    """
    nursery_data, growout_data = prepared
    if nursery_data.empty or not nursery_data.date.equals(growout_data.date):
        raise ValueError("Stage inputs require nonempty matching weekly dates")
    if not cfg.initial_weight_g < strategy.transfer_weight_g < cfg.harvest_weight_g:
        raise ValueError("Transfer target must be above initial weight and below harvest target")
    configs = strategy.stage_configs(cfg)
    nursery_cfg = replace(configs["nursery"], harvest_weight_g=strategy.transfer_weight_g,
                          harvest_fasting_degree_days=None, harvest_fasting_days=strategy.transfer_fasting_days)
    nursery, summary = run_cage_harvest(nursery_data, nursery_cfg)
    transferred = summary.policy_status.iloc[0] == "harvested"
    last = nursery.index[-1]
    nursery["stage"] = "nursery"
    nursery["moved_fish"] = nursery.harvested_fish
    nursery["moved_biomass_kg"] = nursery.harvested_biomass_kg
    nursery[["harvested_fish", "harvested_biomass_kg"]] = 0.
    nursery["harvest_date"] = pd.NaT
    nursery["harvest_mean_weight_kg"] = float("nan")
    nursery["harvest_reached"] = False
    if transferred:
        nursery.loc[last, "operation_fasting_days"] = strategy.transfer_fasting_days
    frames = [nursery]
    tail = growout_data.iloc[len(nursery):]
    if transferred and not tail.empty:
        # Carry the last nursery week's treatment effect into the first grow-out week.
        effect = aggregate_treatment_effect(treatment_events(nursery_data.iloc[last], nursery_cfg), nursery_cfg)
        growout_cfg = replace(configs["growout"], initial_fish=float(nursery.moved_fish.iloc[-1]),
                              initial_weight_g=float(nursery.weight_end_g.iloc[-1]))
        template = run_simulation(tail, growout_cfg, stop_at_harvest=False, stop_at_constraint=False,
                                  start_week_index=len(nursery), initial_post_coverage=effect["coverage"],
                                  initial_post_delta_tgc=effect["post_delta_tgc"])
        growout, summary = run_cage_harvest(tail, growout_cfg, biological_template=template)
        frames.append(growout.assign(stage="growout"))
    elif transferred:  # input ends in the transfer week: the fish are moved, not harvested
        summary.loc[0, ["policy_status", "harvest_date", "harvest_mean_weight_kg", "harvested_fish",
                        "harvested_biomass_kg", "remaining_fish", "remaining_biomass_kg"]] = [
            "target_not_reached_within_input", pd.NaT, float("nan"), 0., 0.,
            nursery.moved_fish.iloc[-1], nursery.moved_biomass_kg.iloc[-1]]
    result = pd.concat(frames, ignore_index=True)
    for name in ["baseline_deaths", "treatment_deaths", "harvested_fish", "harvested_biomass_kg", "feed_kg"]:
        result["cumulative_" + name] = result[name].cumsum()
    for name in ["baseline_deaths", "treatment_deaths", "feed_kg"]:
        summary.loc[0, "cumulative_" + name] = result[name].sum()
    summary.loc[0, "observed_start_date"] = result.date.iloc[0]
    summary.loc[0, "simulated_weeks"] = len(result)
    summary.loc[0, "accounting_residual_fish"] = (cfg.initial_fish - summary.remaining_fish.iloc[0] - result.baseline_deaths.sum()
                                                  - result.treatment_deaths.sum() - result.harvested_fish.sum())
    summary["transfer_date"] = nursery.state_date.iloc[-1] if transferred else pd.NaT
    summary["transfer_weight_kg"] = nursery.weight_end_g.iloc[-1] / 1000 if transferred else float("nan")
    summary["transfer_fish"] = nursery.moved_fish.iloc[-1] if transferred else 0.
    summary["nursery_weeks"] = len(nursery)
    summary["growout_weeks"] = len(result) - len(nursery)
    return result, summary
