"""Reports for the shared cage harvest schedule."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .comparison import ORDER, LABELS, COLORS


def _has_open_phase(scenario_id):
    return scenario_id == "conventional_matched" or scenario_id.startswith("semi_closed_to_open")


def write_harvest_report(weekly, summary, cfg, output):
    cycles = sorted(summary.cycle_id.unique())
    styles = list(zip(ORDER, LABELS, COLORS))
    if "semi_closed_to_open" in set(summary.scenario_id):
        styles.append(("semi_closed_to_open", "Semi-closed to open at 1 kg", "tab:orange"))
    for scenario_id, weight_g, color in (
        ("semi_closed_to_open_700g", 700, "tab:brown"),
        ("semi_closed_to_open_1500g", 1500, "tab:gray"),
        ("semi_closed_to_open_2000g", 2000, "tab:green"),
    ):
        if scenario_id in set(summary.scenario_id):
            styles.append((scenario_id, f"Semi-closed to open at {weight_g} g", color))
    if "semi_closed_to_submerged" in set(summary.scenario_id):
        styles.append(("semi_closed_to_submerged", "Semi-closed to submerged at 1 kg", "tab:purple"))
    for scenario_id, weight_g, color in (
        ("semi_closed_to_submerged_700g", 700, "tab:cyan"),
        ("semi_closed_to_submerged_1500g", 1500, "tab:olive"),
        ("semi_closed_to_submerged_2000g", 2000, "tab:pink"),
    ):
        if scenario_id in set(summary.scenario_id):
            styles.append((scenario_id, f"Semi-closed to submerged at {weight_g} g", color))
    fig, axes = plt.subplots(len(cycles), 3, figsize=(16,4*len(cycles)), squeeze=False)
    for i, cycle in enumerate(cycles):
        for name, label, color in styles:
            g = weekly.loc[weekly.cycle_id.eq(cycle)&weekly.scenario_id.eq(name)]
            harvest = g.loc[g.harvested_fish.gt(0)]
            line_style = "--" if _has_open_phase(name) else "-"
            axes[i,0].plot(g.state_date,g.biomass_end_kg/1000,color=color,label=label,linestyle=line_style)
            axes[i,0].scatter(harvest.state_date,harvest.biomass_end_kg/1000,marker='v',color=color)
            axes[i,1].plot(g.state_date,g.weight_end_g/1000,color=color,linestyle=line_style)
            axes[i,1].scatter(harvest.state_date,harvest.harvest_mean_weight_kg,color=color)
            axes[i,2].step(g.state_date,g.cumulative_harvested_biomass_kg/1000,where='post',color=color,linestyle=line_style)
            if 'transfer_occurred' in g:
                transfers = g.loc[g.transfer_occurred.eq(True)]
                axes[i,1].scatter(transfers.state_date,transfers.weight_end_g/1000,marker='D',color=color)
            if g.policy_violation.iloc[-1]:
                axes[i,0].scatter(g.state_date.iloc[-1],g.peak_biomass_kg.iloc[-1]/1000,color=color,marker='x',s=70)
        axes[i,0].axhline(cfg.site_mab_kg/1000,color='red',ls='--')
        for threshold in (cfg.minimum_partial_harvest_weight_g,cfg.harvest_weight_g):
            axes[i,1].axhline(threshold/1000,color='grey',ls='--')
        fallow = summary.loc[summary.cycle_id.eq(cycle),'observed_fallow_start'].iloc[0]
        for ax, ylabel in zip(axes[i],['Closing live biomass (t)','Mean weight (kg)','Cumulative harvested live biomass (t)']):
            ax.axvline(fallow,color='grey',ls=':')
            ax.set(title=f'Cycle {cycle}',ylabel=ylabel)
            ax.tick_params(axis='x',rotation=30)
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc='upper center',ncol=2,fontsize=9)
    fig.suptitle('Cage harvest: dashed lines = open phase; triangles = cage emptied; dots = harvest weight; diamonds = transfer; dotted vertical lines = observed fallow',y=.93,fontsize=10)
    fig.tight_layout(rect=(0,0,1,.89))
    fig.savefig(output/'harvest_policy.png',dpi=160)
    plt.close(fig)
    lines = ['# Shared cage harvest policy (increment 3)', '',
        f'{cfg.harvest_cages_per_week} cage(s) per week; {cfg.harvest_fasting_days:g} fasting days for the selected cage; planned mean-weight window {cfg.minimum_partial_harvest_weight_g/1000:g}-{cfg.harvest_weight_g/1000:g} kg.',
        'Fasting duration is a provisional assumption, not a universal recommendation. Transport capacity is unverified unless harvest_max_batch_biomass_kg is configured; cage operations do not represent verified boatloads.',
        'The scheduler tests delaying collection by one week, then emptying eligible cages in weekly slots. It begins clearance when delay would violate capacity or the upper weight limit. Once started, it collects eligible cages each week. Start-week mean weight must meet the minimum. The horizon is at most ceil(occupied cages / weekly slots)+1 weeks, using only available replay inputs.',
        'This is a deterministic perfect-information heuristic, not an optimal harvest plan or an operational forecast. A flagged failure does not prove no other schedule exists. No temperatures or treatments are extrapolated beyond observed active periods.',
        'Each cage retains its own state. Only selected cages receive harvest fasting. On the treatment-covered fraction, fasting periods are assumed maximally overlapping because treatment dates are unknown. Original treatment coverage fractions are applied uniformly to occupied cages; actual cage identities are unknown.',
        'All fish grow, receive feed on feeding days, and experience baseline then treatment mortality before end-week collection. Pre-mortality capacity checks precede collection. Empty cages provide no density dilution for occupied cages. Fasting models lost growth and feed, without adding shrinkage or transport mortality.',
        'Depth, oxygen, air access and the unverified 60 m installation requirement remain unchanged. Operational clearance does not establish submerged-site feasibility.', '',
        f'Semi-closed is full-cycle: 35 m intake, 45 kg/m3 ceiling, {cfg.cages} assumed 60,000 m3 units, zero eligible lice episodes. Shared stocking of {cfg.initial_fish:,} fish, MAB and harvest policy; background mortality assumed 2% over 78 weeks for semi-closed versus 10% for the others. No transfer or verified site approval is implied.',
        'Staged scenarios: one nursery unit transfers to six grow-out cages at its configured target weight (700 g, 1,000 g, 1,500 g or 2,000 g for both open and submerged scenarios), with 3 transfer-fasting days and zero additional transfer deaths. Grow-out may be conventional or submerged, with temperature exposure and treatment schedules from its configured strategy. Fish, age and cumulative accounts continue; the nursery 600,000-fish capacity is an unverified scenario assumption. See details/transfer_events.csv.',
        '| Cycle | Scenario | Status | First harvest | End date | Cages harvested | Harvested biomass (t) | Mean harvest weight (kg) | Fish remaining |',
        '|---|---|---|---|---|---:|---:|---:|---:|']
    for c in summary.itertuples():
        first = str(c.first_harvest_date.date()) if c.harvest_operation_count else '-'
        lines.append(f'| {c.cycle_id} | {c.scenario_id} | {c.policy_status} | {first} | {c.end_date:%Y-%m-%d} | {c.harvest_operation_count} | {c.harvested_biomass_kg/1000:.2f} | {c.harvest_mean_weight_kg:.3f} | {c.remaining_fish:,.0f} |')
    lines += ['', 'Fish and biomass balances are exported and tested. Mean site weight is fish-number-weighted over remaining fish; after final clearance it retains the last pre-harvest mean for reference only.',
        'details/harvest_events.csv lists each cage collection, its fish count, live biomass, weight and fasting. details/cage_results.csv contains every cage-week, including empty cages. details/weekly_results.csv aggregates the site; cycle_summary.csv reports outcomes.',
        'Rerun python run_harvest_comparison.py to overwrite these outputs. run_manifest.json must say complete. Historical diagnostic outputs remain separate.',
        'Specification and evidence: docs/assumptions/harvesting.md; Word specification revision 0.11, Appendices E-I; docs/assumptions/semi_closed.md.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
