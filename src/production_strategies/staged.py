"""One-cohort, two-stage production using existing technology and biology modules."""
from dataclasses import dataclass, replace
import json
import math
import pandas as pd
from aquaculture_model.biology import run_simulation
from aquaculture_model.cage_harvest import SharedRows, run_cage_harvest
from aquaculture_model.treatments import treatment_events, aggregate_treatment_effect
from . import conventional, semi_closed, submerged
from .base import StrategyConfig
from .transfer import allocate_transfer


@dataclass(frozen=True)
class StagedStrategyConfig:
    scenario_id: str
    nursery: StrategyConfig
    growout: StrategyConfig
    transfer_weight_g: float = 1000.
    transfer_fasting_days: float = 3.
    nursery_cages: int = 1
    nursery_max_fish_per_cage: int = 600000
    technology: str = 'staged'
    temperature_source: str = 'preventlice'

    def __post_init__(self):
        if self.nursery.technology != 'semi_closed' or self.growout.technology not in {'conventional', 'submerged'}:
            raise ValueError('Staged strategies require a semi-closed nursery followed by conventional or submerged grow-out')
        if self.nursery_cages != 1:
            raise ValueError('First staged strategy supports one nursery unit')
        if not isinstance(self.nursery_max_fish_per_cage,int) or self.nursery_max_fish_per_cage <= 0:
            raise ValueError('Nursery fish capacity must be an explicit positive integer')
        if not math.isfinite(self.transfer_weight_g) or self.transfer_weight_g <= 0:
            raise ValueError('Transfer weight must be positive and finite')
        if not math.isfinite(self.transfer_fasting_days) or not 0 <= self.transfer_fasting_days <= 7:
            raise ValueError('Transfer fasting must be between zero and seven days')

    def stage_configs(self, shared):
        return dict(nursery=replace(self.nursery.model_config(shared), cages=self.nursery_cages,
                                   max_fish_per_cage=self.nursery_max_fish_per_cage),
                    growout=self.growout.model_config(shared))

    def model_config(self, shared):
        # Shared summary fields describe the receiving configuration; stage
        # overrides are explicitly exported separately by the runner.
        return self.growout.model_config(shared)

    @property
    def minimum_site_depth_m(self):
        depths = [d for d in (self.nursery.minimum_site_depth_m, self.growout.minimum_site_depth_m) if d is not None]
        return max(depths) if depths else None

    @property
    def depth_min_m(self):
        return float('nan')  # exposure changes by stage

    @property
    def depth_max_m(self):
        return float('nan')


def load_staged_strategy(path, technologies):
    settings=json.loads(path.read_text(encoding='utf-8-sig'))
    lookup={s.scenario_id:s for s in technologies}
    nursery=lookup[settings.pop('nursery_scenario_id')]
    growout=lookup[settings.pop('growout_scenario_id')]
    return StagedStrategyConfig(nursery=nursery,growout=growout,**settings)


def prepare(active, profile, strategy, cfg):
    configs=strategy.stage_configs(cfg)
    nursery,audit=semi_closed.prepare(active,profile,strategy.nursery,configs['nursery'])
    audit=audit.assign(stage='nursery') if not audit.empty else audit
    if strategy.growout.technology == 'submerged':
        # Same lice-exposure rule as the full-cycle submerged strategy; its audit
        # describes the grow-out stage and is matched to grow-out weeks by the runner.
        growout,growout_audit=submerged.prepare(active,profile,strategy.growout,configs['growout'])
        if not growout_audit.empty:
            audit=pd.concat([audit,growout_audit.assign(stage='growout')],ignore_index=True)
    else:
        growout=conventional.prepare(active,profile,strategy.growout)
    return (nursery.reset_index(drop=True),growout.reset_index(drop=True)),audit


def run(prepared, strategy, cfg):
    """Nursery until the first fasting-adjusted 1 kg boundary, then shared harvest.

    No transfer mortality is added. Both stages occupy the same locality; no
    overlapping batches or resetting of biological age is permitted.
    """
    nursery_data,open_data=prepared
    if nursery_data.empty or not nursery_data.date.equals(open_data.date):
        raise ValueError("Stage inputs require nonempty matching weekly dates")
    configs=strategy.stage_configs(cfg)
    nursery_cfg,open_cfg=configs['nursery'],configs['growout']
    harvest_minimum = cfg.harvest_weight_g if cfg.harvest_policy == 'whole_cohort' else cfg.minimum_partial_harvest_weight_g
    if not cfg.initial_weight_g < strategy.transfer_weight_g < harvest_minimum:
        raise ValueError('Transfer target must be above initial weight and below harvest minimum')
    if cfg.harvest_policy not in ('whole_cohort', 'cage_by_cage'):
        raise ValueError('Staged operations require whole-cohort or cage-by-cage harvest policy')
    fish,weight=float(cfg.initial_fish),float(cfg.initial_weight_g)
    post_q=post_delta=0.
    sources=[]
    transferred=False
    allocation=None
    transfer_log=[]
    for t in range(len(nursery_data)):
        state_cfg=replace(nursery_cfg,initial_fish=fish,initial_weight_g=weight)
        obs=nursery_data.iloc[t:t+1]
        args=dict(stop_at_harvest=False,stop_at_constraint=False,start_week_index=t,
                  initial_post_coverage=post_q,initial_post_delta_tgc=post_delta)
        # Forecast collection weight with fasting. Only impose fasting when
        # this week can actually meet the target; no repeated preparatory fasts.
        candidate=run_simulation(obs,state_cfg,additional_fasting_days=strategy.transfer_fasting_days,**args).iloc[0].to_dict()
        planned=candidate['weight_end_g'] >= strategy.transfer_weight_g
        row=(candidate if planned else run_simulation(obs,state_cfg,**args).iloc[0].to_dict())
        row['additional_fasting_days']=strategy.transfer_fasting_days if planned else 0.
        sources.append(row)
        effect=aggregate_treatment_effect(treatment_events(obs.iloc[0],state_cfg),state_cfg)
        post_q,post_delta=effect['coverage'],effect['post_delta_tgc']
        fish,weight=row['fish_end'],row['weight_end_g']
        nursery_ok=all(row[k] for k in ('pre_mortality_mab_ok','pre_mortality_density_ok','mab_ok','density_ok','fish_count_ok'))
        if not nursery_ok:
            break
        if planned:
            allocation,receiving=allocate_transfer(fish,weight,open_cfg)
            transferred=allocation is not None
            transfer_log.append(dict(date=row['state_date'],status='transferred' if transferred else 'receiving_capacity_infeasible',
                from_stage='nursery',to_stage='growout',mean_weight_kg=weight/1000,
                fish_before=fish,fish_after=fish,transfer_deaths=0.,biomass_before_kg=fish*weight/1000,
                biomass_after_kg=fish*weight/1000,from_cages=1,to_cages=open_cfg.cages,
                fish_per_receiving_cage=fish/open_cfg.cages,fasting_days=strategy.transfer_fasting_days,
                receiving_mab_ok=receiving['mab_ok'],receiving_density_ok=receiving['density_ok'],
                receiving_fish_count_ok=receiving['fish_count_ok']))
            break
    nursery,summary=run_cage_harvest(nursery_data.iloc[:len(sources)],nursery_cfg,
                                    biological_template=pd.DataFrame(sources))
    cage_rows=nursery.attrs.pop('cage_results')
    nursery['stage']='nursery'
    nursery['stage_technology']='semi_closed'
    nursery['stage_baseline_cycle_mortality']=nursery_cfg.baseline_cycle_mortality
    nursery['stage_cages']=nursery_cfg.cages
    nursery['stage_cage_volume_m3']=nursery_cfg.cage_volume_m3
    nursery['stage_max_density_kg_m3']=nursery_cfg.max_density_kg_m3
    nursery['stage_end']='nursery'
    nursery['transfer_fasting_days']=nursery.additional_fasting_days
    nursery['transfer_occurred']=False
    nursery['transfer_deaths']=0.
    for row in cage_rows:
        row.update(stage='nursery',row_kind='biology',transfer_in_fish=0.,transfer_out_fish=0.,
                   transfer_in_biomass_kg=0.,transfer_out_biomass_kg=0.,
                   transfer_fasting_days=float(nursery.loc[nursery.date.eq(row['date']),'transfer_fasting_days'].iloc[0]))
    frames=[nursery]
    if transferred:
        date=transfer_log[0]['date']
        # Read back the shared cage engine state to avoid independent ledger drift.
        fish=float(nursery.fish_end.iloc[-1]);weight=float(nursery.weight_end_g.iloc[-1])
        allocation,_=allocate_transfer(fish,weight,open_cfg)
        index=nursery.index[-1]
        nursery.loc[index,'transfer_occurred']=True
        nursery.loc[index,'stage_end']='growout'
        nursery.loc[index,'occupied_cages']=open_cfg.cages
        nursery.loc[index,'fish_per_cage']=fish/open_cfg.cages
        nursery.loc[index,'max_fish_per_occupied_cage']=fish/open_cfg.cages
        nursery.loc[index,'density_kg_m3']=fish*weight/1000/open_cfg.cages/open_cfg.cage_volume_m3
        last_cage=cage_rows[-1]
        last_cage.update(transfer_out_fish=fish,transfer_out_biomass_kg=fish*weight/1000,
                         fish_end=0.,biomass_end_kg=0.,density_end_kg_m3=0.,occupied=False)
        # Zero-duration receiving rows make cage-level conservation explicit.
        for i,n in enumerate(allocation):
            cage_rows.append(dict(date=date,state_date=date,cage_id=i+1,stage='growout',row_kind='transfer_in',
                fish_start=0.,fish_end=n,weight_start_g=weight,weight_end_g=weight,
                biomass_end_kg=n*weight/1000,baseline_deaths=0.,treatment_deaths=0.,feed_kg=0.,
                biomass_growth_kg=0.,mortality_biomass_kg=0.,peak_biomass_kg=n*weight/1000,
                density_end_kg_m3=n*weight/1000/open_cfg.cage_volume_m3,harvest_fasting_days=0.,
                harvested_fish=0.,harvested_biomass_kg=0.,occupied=True,transfer_in_fish=n,
                transfer_out_fish=0.,transfer_in_biomass_kg=n*weight/1000,transfer_out_biomass_kg=0.,transfer_fasting_days=0.))
        tail=open_data.iloc[len(sources):]
        if not tail.empty:
            state_cfg=replace(open_cfg,initial_fish=fish,initial_weight_g=weight)
            template=run_simulation(tail,state_cfg,stop_at_harvest=False,stop_at_constraint=False,
                                    start_week_index=len(sources),initial_post_coverage=post_q,initial_post_delta_tgc=post_delta)
            growout,summary=run_cage_harvest(tail,state_cfg,biological_template=template)
            for row in growout.attrs.pop('cage_results'):
                row.update(stage='growout',row_kind='biology',transfer_in_fish=0.,transfer_out_fish=0.,
                           transfer_in_biomass_kg=0.,transfer_out_biomass_kg=0.,transfer_fasting_days=0.)
                cage_rows.append(row)
            growout['stage']='growout';growout['stage_end']='growout'
            growout['stage_technology']=strategy.growout.technology
            growout['stage_baseline_cycle_mortality']=open_cfg.baseline_cycle_mortality
            growout['stage_cages']=open_cfg.cages
            growout['stage_cage_volume_m3']=open_cfg.cage_volume_m3
            growout['stage_max_density_kg_m3']=open_cfg.max_density_kg_m3
            growout['transfer_fasting_days']=0.;growout['transfer_occurred']=False;growout['transfer_deaths']=0.
            frames.append(growout)
    elif transfer_log:
        nursery.loc[nursery.index[-1],'policy_violation']='receiving_capacity_infeasible'
        nursery.loc[nursery.index[-1],'policy_capacity_violation']=True
        summary.loc[0,'policy_status']='receiving_capacity_infeasible'
    result=pd.concat(frames,ignore_index=True)
    for column in ['baseline_deaths','treatment_deaths','harvested_fish','harvested_biomass_kg','feed_kg']:
        result['cumulative_'+column]=result[column].cumsum()
    last=result.iloc[-1]
    summary.loc[0,'policy']='staged_'+cfg.harvest_policy
    summary.loc[0,'observed_start_date']=result.date.iloc[0]
    summary.loc[0,'simulated_weeks']=len(result)
    for name in ['baseline_deaths','treatment_deaths','feed_kg']:
        summary.loc[0,'cumulative_'+name]=result[name].sum()
    summary.loc[0,'remaining_fish']=last.fish_end
    summary.loc[0,'remaining_biomass_kg']=last.biomass_end_kg
    summary.loc[0,'occupied_cages']=last.occupied_cages
    summary.loc[0,'accounting_residual_fish']=cfg.initial_fish-last.fish_end-result.baseline_deaths.sum()-result.treatment_deaths.sum()-result.harvested_fish.sum()
    summary['transfer_date']=transfer_log[0]['date'] if transferred else pd.NaT
    summary['transfer_status']='transferred' if transferred else (transfer_log[0]['status'] if transfer_log else 'not_reached')
    summary['transfer_weight_kg']=weight/1000 if transferred else float('nan')
    summary['transfer_fish']=transfer_log[0]['fish_after'] if transferred else 0.
    summary['nursery_weeks']=len(nursery)
    summary['growout_weeks']=len(result)-len(nursery)
    summary['cumulative_transfer_deaths']=0.
    if transfer_log and not transferred:
        summary.loc[0,'first_capacity_violation_date']=last.state_date
        summary.loc[0,'first_policy_violation_date']=last.state_date
    result.attrs['cage_results']=SharedRows(cage_rows)
    result.attrs['transfer_events']=SharedRows(transfer_log)
    return result,summary
