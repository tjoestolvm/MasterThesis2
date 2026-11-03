"""Per-cycle comparison table from the biological outputs."""
import pandas as pd

STYLES = {'conventional_matched': ('Conventional','black'), 'submerged': ('Submerged','tab:blue'),
          'semi_closed': ('Semi-closed','tab:green'), 'semi_closed_to_open': ('Semi-closed to open','tab:orange')}


def comparison_table(weekly, summary):
    """Summarise occupied weeks; harvest is never counted as mortality."""
    rows = []
    for s in summary.itertuples(index=False):
        g = weekly.loc[weekly.scenario_id.eq(s.scenario_id)]
        start = pd.Timestamp(s.observed_start_date)
        def days(date):
            return (pd.Timestamp(date)-start).days if pd.notna(date) else float('nan')
        completed = s.policy_status == 'harvested'
        rows.append(dict(cycle_id=s.cycle_id, scenario_id=s.scenario_id, strategy=STYLES[s.scenario_id][0],
            policy_status=s.policy_status, first_harvest_date=s.first_harvest_date,
            final_harvest_date=s.harvest_date if completed else pd.NaT,
            days_to_first_harvest=days(s.first_harvest_date),
            days_to_final_harvest=days(s.harvest_date) if completed else float('nan'),
            harvested_fish=s.harvested_fish, harvested_live_biomass_t=s.harvested_biomass_kg/1000,
            mean_harvest_weight_kg=s.harvest_mean_weight_kg,
            background_deaths_percent=100*s.cumulative_baseline_deaths/s.initial_fish,
            treatment_deaths_percent=100*s.cumulative_treatment_deaths/s.initial_fish,
            harvested_percent=100*s.harvested_fish/s.initial_fish,
            remaining_percent=100*s.remaining_fish/s.initial_fish,
            weeks_after_observed_fallowing=getattr(s,'weeks_beyond_observed_fallow',0),
            remaining_fish=s.remaining_fish, remaining_biomass_t=s.remaining_biomass_kg/1000,
            cumulative_feed_t=s.cumulative_feed_kg/1000,
            retained_treatment_weeks=int(g.treatment_count.gt(0).sum()),
            eligible_lice_weeks=getattr(s, 'eligible_episodes', float('nan')),
            lice_exposure_ratio=getattr(s, 'lice_exposure_ratio', float('nan')),
            retained_lice_share=getattr(s, 'retained_lice_share', float('nan')),
            treatment_weighted_exposure=g.treatment_coverage.sum(),
            peak_standing_biomass_t=g.peak_biomass_kg.max()/1000,
            capacity_status='pass' if g[['mab_ok','density_ok','fish_count_ok']].all().all() else 'failed'))
    result=pd.DataFrame(rows)
    if 'growth_temperature_outside_table' in weekly:
        by=weekly.groupby('scenario_id')
        result['temperature_boundary_weeks']=result.scenario_id.map(by.growth_temperature_outside_table.sum())
        result['weight_boundary_weeks']=result.scenario_id.map(by.growth_weight_outside_table.sum())
    return result
