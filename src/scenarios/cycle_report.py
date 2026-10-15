"""Single-cycle presentation using existing biological outputs and configurations."""
import pandas as pd
from .figures import growth_figure, biomass_figure, losses_figure, STRATEGIES

STYLES = {**{sid: (label, color) for sid, (label, color, _) in STRATEGIES.items()},
          'conventional_matched': ('Conventional','black'), 'submerged': ('Submerged','tab:blue'),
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
            capacity_status='pass' if g[['mab_ok','density_ok','fish_count_ok']].all().all() else 'failed',
            harvest_window_status='not_applicable' if 'whole_cohort' in s.policy else 'failed' if g.policy_violation.eq('harvest_window_infeasible').any() else
                ('not_fully_evaluated' if s.policy_status=='capacity_infeasible' else 'pass')))
    result=pd.DataFrame(rows)
    if 'growth_temperature_outside_table' in weekly:
        by=weekly.groupby('scenario_id')
        result['temperature_boundary_weeks']=result.scenario_id.map(by.growth_temperature_outside_table.sum())
        result['weight_boundary_weeks']=result.scenario_id.map(by.growth_weight_outside_table.sum())
    return result


def assumptions_table(cfg, strategies):
    """Expose resolved stage-specific assumptions rather than historical defaults."""
    rows = {}
    for s in strategies:
        configs = s.stage_configs(cfg) if s.technology=='staged' else {'full':s.model_config(cfg)}
        specs = [s.nursery,s.growout] if s.technology=='staged' else [s]
        def values(field):
            return ' → '.join(f'{getattr(c,field):g}' for c in configs.values())
        rows[STYLES[s.scenario_id][0]] = {
            'Harvest policy':cfg.harvest_policy, 'Harvest target (kg)':f'{cfg.harvest_weight_g/1000:g}',
            'Harvest fasting (days)':f'{cfg.harvest_fasting_days:g}',
            'Site MAB (t)':f'{cfg.site_mab_kg/1000:,.0f}',
            'Initial fish': f'{cfg.initial_fish:,}', 'Initial weight (g)':f'{cfg.initial_weight_g:g}',
            'Cages (nursery → receiving for staged)':values('cages'),
            'Cage volume (m³)':values('cage_volume_m3'), 'Density ceiling (kg/m³)':values('max_density_kg_m3'),
            'Fish-count ceiling per cage':values('max_fish_per_cage'),
            'Temperature depth (m)':' → '.join(f'{t.depth_min_m}–{t.depth_max_m}' for t in specs),
            f'Background loss reference ({cfg.mortality_reference_weeks} weeks)':
                ' → '.join(f'{100*c.baseline_cycle_mortality:g}%' for c in configs.values()),
            'Treatment removal':{'conventional':'None',
                'submerged':(f'Keeps R^{s.lice_exposure_power:g} of eligible lice weeks (R = lice exposure at depth)'
                             if getattr(s, 'lice_exposure_power', None) else 'Eligible weeks 1, 3, 5, …'),
                'semi_closed':'All eligible lice weeks',
                'staged':('All eligible lice weeks in nursery; none in open stage' if s.technology=='staged' and s.growout.technology=='conventional'
                          else 'All eligible lice weeks in nursery; submerged rule in grow-out')}[s.technology],
            'Transfer weight (kg)':f'{s.transfer_weight_g/1000:g}' if s.technology=='staged' else 'Not applicable'}
    return pd.DataFrame(rows).rename_axis('Parameter').reset_index()


def markdown_table(frame):
    """Render without an optional tabulate dependency."""
    def cell(x):
        if pd.isna(x): return '—'
        return f'{x:,.2f}' if isinstance(x,float) else str(x).replace('|','/')
    return '\n'.join(['| '+' | '.join(frame.columns)+' |','| '+' | '.join(['---']*len(frame.columns))+' |',
        *['| '+' | '.join(cell(x) for x in row)+' |' for row in frame.itertuples(index=False,name=None)]])


def write_cycle_report(weekly, summary, cfg, strategies, output, *, site_name, site_key):
    """Overwrite two tables, three figures and a readable single-cycle report."""
    if summary.cycle_id.nunique()!=1:
        raise ValueError('Focused report requires exactly one cycle')
    cycle=int(summary.cycle_id.iloc[0])
    table=comparison_table(weekly,summary)
    assumptions=assumptions_table(cfg,strategies)
    table.to_csv(output/'comparison_summary.csv',index=False)
    assumptions.to_csv(output/'assumptions.csv',index=False)
    title=f'{site_name}, cycle {cycle}'
    growth_figure(weekly,summary,cfg,title,output/'growth_and_temperature.png')
    biomass_figure(weekly,summary,cfg,title,output/'biomass_and_harvest.png')
    losses_figure(table,title,output/'cohort_outcomes.png')
    presented=table.drop(columns=['cycle_id','scenario_id']).set_index('strategy').T.reset_index().rename(columns={'index':'Outcome'})
    lines=[f'# {site_name} (locality {cfg.locality_id}): cycle {cycle} biological comparison','',
        f'Growth engine: **{cfg.growth_engine}**.', '',
        'Conditional scenarios under shared equations and harvest rules; no profitability ranking or independent biological validation.',
        '', '## Scenario assumptions','',markdown_table(assumptions),'',
        f'Skretting table growth ({cfg.growth_table_path}); {cfg.growth_table_boundary_policy} boundary policy. ' +
        (f'Weight-dependent FCR from the growth table ({cfg.growth_table_path}). ' if cfg.fcr_source == 'table'
         else f'Shared FCR {cfg.fcr:g}. ') +
        f'MAB {cfg.site_mab_kg/1000:,.0f} t. '
        f'Whole-cohort harvest at the first fasting-adjusted weekly mean reaching {cfg.harvest_weight_g/1000:g} kg; '
        f'{cfg.harvest_fasting_days:g} fasting days for all fish in that week. No cage slots, upper weight limit or vessel capacity is imposed. '
        'The staged nursery is additional infrastructure with an unverified fish-count exception. Physical site suitability remains unverified.',
        '', '## Biological outcomes','',markdown_table(presented),'',
        'Days are elapsed from assumed stocking. Death percentages use initial fish. '
        'Weighted exposure sums weekly retained treatment-coverage fractions, not independent whole-site treatments. '
        'Treatment counts cover simulated production only, including the final harvest week. '
        'Peak biomass uses the pre-mortality capacity proxy; the curve shows closing live biomass. '
        'Pass means no recorded breach in simulated weeks, not guaranteed future feasibility. '
        'Incomplete scenarios retain fish and have no final-harvest date. '
        'Production may continue up to the configured extension beyond observed fallowing so that every strategy can reach harvest; '
        'extension weeks use environmental data only, with no intervention records (weeks_after_observed_fallowing).',
        '', '![Growth and temperature](growth_and_temperature.png)','',
        'Top: mean weight; filled circle = whole-cohort harvest (including weekly overshoot above the target), open circle = '
        'not harvested by the end of input, diamond = transfer, cross = policy failure. Second: weight difference from conventional. '
        'Third: weekly exposure temperature. Bottom: weeks with retained treatments. The staged strategy is dashed because it '
        'coincides with semi-closed before transfer and with conventional afterwards.',
        '', '![Biomass and harvest](biomass_and_harvest.png)','',
        'Standing biomass and surviving fish before collection; the final point is the harvested (filled) or remaining (open) stock.',
        '', '![Fish lost by cause](cohort_outcomes.png)','',
        'Losses as a percentage of stocked fish; the axis labels state the harvested or remaining share.',''
        'Survival differences partly reflect assumed background mortality and treatment removal. Semi-closed 2% over 78 weeks '
        'is an extrapolated reference, not a measured full-cycle result. Equal fish numbers do not imply equal investment or utilisation.',
        '', '## Reproduce','',f'Run `python run_harvest_comparison.py --site {site_key} --cycle {cycle}` to overwrite these files. '
        'Adjust scenarios in `config/scenarios/` and site entries in `config/sites.json`. The selected engine is recorded in the manifest; other biological coefficients are shared. '
        'Use results only when `run_manifest.json` says `complete`. '
        '`details/` contains full summaries, weekly/cage states and treatment, harvest and transfer audits.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    with (output/'REPORT.md').open('a',encoding='utf-8') as f:
        f.write('\n## Growth source\n\nSkretting (2012), publicly reproduced by Havbrukslare (NMBU): '
                'https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . '
                'Bilinear interpolation; seven daily percentage updates per weekly temperature. '
                'The table spans 1-20 C and 30-5250 g. Boundary holding is an explicit approximation; '
                'audit counts include within-week potential growth. TGC is retained only as a reference '
                'for treatment recovery losses. FCR remains 1.25. See docs/SKRETTING_GROWTH.md.\n')
