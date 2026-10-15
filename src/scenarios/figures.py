"""Thesis-ready figures for one site and cycle; plotting only, no model logic.

Sized for an A4 text width (6.3 in) at 300 dpi. Strategy colours are a validated
colour-blind-safe set; the staged strategy is also dashed because it shares its
trajectory with semi-closed before transfer and with conventional afterwards.
"""
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

WIDTH = 6.3
INK, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'
# scenario_id: (label, colour, line style); drawing order is the dict order.
STRATEGIES = {
    'conventional_matched': ('Conventional', '#2b2b29', '-'),
    'submerged': ('Submerged', '#2a78d6', '-'),
    'semi_closed': ('Semi-closed', '#1baf7a', '-'),
    'semi_closed_to_open': ('Semi-closed → open', '#eb6834', (0, (4, 2))),
    # Transfer-weight variants and submerged grow-out (Aksel's post-smolt scenarios).
    'semi_closed_to_open_700g': ('Semi-closed → open (700 g)', '#f4a582', (0, (4, 2))),
    'semi_closed_to_open_1500g': ('Semi-closed → open (1,500 g)', '#c2410c', (0, (4, 2))),
    'semi_closed_to_open_2000g': ('Semi-closed → open (2,000 g)', '#7c2d12', (0, (4, 2))),
    'semi_closed_to_submerged': ('Semi-closed → submerged', '#7c3aed', (0, (1, 1.5))),
    'semi_closed_to_submerged_700g': ('Semi-closed → submerged (700 g)', '#c4b5fd', (0, (1, 1.5))),
    'semi_closed_to_submerged_1500g': ('Semi-closed → submerged (1,500 g)', '#5b21b6', (0, (1, 1.5))),
    'semi_closed_to_submerged_2000g': ('Semi-closed → submerged (2,000 g)', '#2e1065', (0, (1, 1.5))),
}
BACKGROUND, TREATMENT = '#4a3aa7', '#e34948'
STYLE = {
    'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5, 'legend.fontsize': 8,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
    'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': .6, 'axes.axisbelow': True,
    'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight', 'figure.dpi': 100,
}


def _series(weekly, summary):
    """Yield (summary row, weekly rows, label, colour, style) in fixed drawing order."""
    rows = {s.scenario_id: s for s in summary.itertuples(index=False)}
    for scenario_id, (label, color, style) in STRATEGIES.items():
        if scenario_id in rows:
            g = weekly.loc[weekly.scenario_id.eq(scenario_id)].sort_values('date')
            yield rows[scenario_id], g, label, color, style


def _harvested(s):
    return s.policy_status == 'harvested'


def _outcome(s, g):
    if _harvested(s):
        return f'harvested {pd.Timestamp(s.harvest_date):%d %b %Y}, {s.harvest_mean_weight_kg:.2f} kg'
    if s.policy_status == 'target_not_reached_within_input':
        return f'{g.weight_end_g.iloc[-1]/1000:.2f} kg at fallowing, not harvested'
    return f'stopped: {s.policy_status.replace("_", " ")}'


def _end_marker(ax, s, x, y, color):
    """Filled circle: harvest. Open circle: not harvested. Cross: policy failure."""
    if _harvested(s):
        ax.plot(x, y, 'o', color=color, ms=4.5, zorder=6)
    elif s.policy_status == 'target_not_reached_within_input':
        ax.plot(x, y, 'o', mfc='white', mec=color, mew=1.3, ms=4.5, zorder=6)
    else:
        ax.plot(x, y, 'x', color=color, ms=6, mew=1.5, zorder=6)


def _fallow(axes, summary, label_ax):
    fallow = pd.Timestamp(summary.observed_fallow_start.iloc[0])
    for ax in axes:
        ax.axvline(fallow, color=MUTED, ls=':', lw=1)
    label_ax.annotate('Observed fallowing', (fallow, .3), xycoords=('data', 'axes fraction'),
                      xytext=(-3, 0), textcoords='offset points', ha='right', va='center',
                      rotation=90, fontsize=7, color=MUTED)


def _dates(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b\n%Y'))


def growth_figure(weekly, summary, cfg, title, path):
    """Weight, weight relative to conventional, exposure temperature, retained treatments."""
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(4, 1, figsize=(WIDTH, 7.6), sharex=True,
                                 gridspec_kw=dict(height_ratios=[3, 1.6, 1.6, .9], hspace=.12))
        weight, delta, temp, treat = axes
        reference = None
        rows = list(_series(weekly, summary))
        for i, (s, g, label, color, style) in enumerate(rows):
            start = pd.Timestamp(s.observed_start_date)
            x = pd.concat([pd.Series([start]), g.state_date], ignore_index=True)
            w = pd.concat([pd.Series([cfg.initial_weight_g / 1000]), g.weight_end_g / 1000], ignore_index=True)
            weight.plot(x, w, color=color, ls=style, lw=1.6, label=f'{label}: {_outcome(s, g)}')
            _end_marker(weight, s, x.iloc[-1], w.iloc[-1], color)
            if 'transfer_occurred' in g:
                tr = g.loc[g.transfer_occurred.eq(True)]
                weight.plot(tr.state_date, tr.weight_end_g / 1000, 'D', color=color, ms=4, zorder=6)
            series = pd.Series(w.to_numpy(), index=x)
            if reference is None and s.scenario_id == 'conventional_matched':
                reference = series
            if reference is not None:
                d = (series - reference.reindex(series.index)).dropna()
                delta.plot(d.index, d * 1000, color=color, ls=style, lw=1.4)
            temp.step([*g.date, g.state_date.iloc[-1]], [*g.temperature_c, g.temperature_c.iloc[-1]],
                      where='post', color=color, ls=style, lw=1.1)
            weeks = g.loc[g.treatment_count.gt(0), 'date'] + pd.Timedelta(days=3.5)
            treat.plot(weeks, [i] * len(weeks), '|', color=color, ms=7, mew=1.6)
            if weeks.empty:
                treat.annotate('none', (0, i), xycoords=('axes fraction', 'data'), xytext=(4, 0),
                               textcoords='offset points', va='center', fontsize=7, color=MUTED)
        weight.axhline(cfg.harvest_weight_g / 1000, color=MUTED, ls='--', lw=.9)
        weight.annotate(f'{cfg.harvest_weight_g/1000:g} kg harvest target', (0, cfg.harvest_weight_g / 1000),
                        xycoords=('axes fraction', 'data'), xytext=(2, 3), textcoords='offset points',
                        fontsize=7, color=MUTED)
        weight.set(ylabel='Mean weight (kg)', ylim=(0, cfg.harvest_weight_g / 1000 * 1.12))
        delta.axhline(0, color=MUTED, lw=.8)
        delta.set_ylabel('Difference from\nconventional (g)')
        temp.set_ylabel('Exposure\ntemperature (°C)')
        treat.set(yticks=range(len(rows)), yticklabels=[r[2] for r in rows], ylim=(len(rows) - .5, -.5))
        treat.tick_params(axis='y', length=0, labelsize=7)
        treat.grid(False, axis='y')
        treat.set_title('Weeks with retained treatments', loc='left', fontsize=7.5, color=MUTED, pad=2)
        _fallow(axes, summary, weight)
        _dates(treat)
        handles, labels = weight.get_legend_handles_labels()
        weight.legend(handles, labels, loc='lower left', bbox_to_anchor=(0, 1.0), ncol=1, handlelength=2.6,
                      labelspacing=.25, borderaxespad=.2)
        weight.set_title(title, loc='left', fontsize=9.5, pad=4 + 13 * len(rows))
        fig.align_ylabels(axes)
        fig.savefig(path)
        plt.close(fig)


def biomass_figure(weekly, summary, cfg, title, path):
    """Standing biomass against MAB, and surviving fish; both before any collection."""
    with plt.rc_context(STYLE):
        fig, (bio, fish) = plt.subplots(2, 1, figsize=(WIDTH, 5.4), sharex=True,
                                        gridspec_kw=dict(height_ratios=[1.4, 1], hspace=.12))
        for s, g, label, color, style in _series(weekly, summary):
            start = pd.Timestamp(s.observed_start_date)
            x = [start, *g.state_date]
            b = [cfg.initial_fish * cfg.initial_weight_g / 1e6, *(g.biomass_before_harvest_kg / 1000)]
            n = [cfg.initial_fish / 1000, *(g.fish_before_harvest / 1000)]
            end = (f'{s.harvested_biomass_kg/1000:,.0f} t harvested' if _harvested(s)
                   else f'{b[-1]:,.0f} t standing at end')
            bio.plot(x, b, color=color, ls=style, lw=1.6, label=f'{label}: {end}')
            fish.plot(x, n, color=color, ls=style, lw=1.4)
            _end_marker(bio, s, x[-1], b[-1], color)
            _end_marker(fish, s, x[-1], n[-1], color)
        mab = cfg.site_mab_kg / 1000
        bio.axhline(mab, color=TREATMENT, ls='--', lw=.9)
        bio.annotate(f'Site MAB {mab:,.0f} t', (0, mab), xycoords=('axes fraction', 'data'),
                     xytext=(2, 3), textcoords='offset points', fontsize=7, color=MUTED)
        bio.set(ylabel='Standing biomass (t)', ylim=(0, mab * 1.1))
        fish.set_ylabel('Surviving fish\n(thousands)')
        low = min(line.get_ydata().min() for line in fish.get_lines())
        fish.set_ylim(low - .15 * (cfg.initial_fish / 1000 - low), cfg.initial_fish / 1000 * 1.01)
        _fallow([bio, fish], summary, bio)
        _dates(fish)
        bio.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=1, handlelength=2.6, labelspacing=.25, borderaxespad=.2)
        bio.set_title(title, loc='left', fontsize=9.5, pad=4 + 13 * summary.scenario_id.nunique())
        fig.align_ylabels([bio, fish])
        fig.savefig(path)
        plt.close(fig)


def losses_figure(table, title, path):
    """Fish lost by cause, with each strategy's end state in its axis label."""
    order = [k for k in STRATEGIES if k in set(table.scenario_id)]
    t = table.set_index('scenario_id').loc[order]
    labels = []
    for sid, r in t.iterrows():
        state = (f'harvested {r.harvested_percent:.1f}%' if r.policy_status == 'harvested'
                 else f'{r.remaining_percent:.1f}% still in cages')
        labels.append(f'{STRATEGIES[sid][0]}\n{state}')
    total = t.background_deaths_percent + t.treatment_deaths_percent
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, .55 * len(t) + 1.1))
        y = range(len(t))
        ax.barh(y, t.background_deaths_percent, height=.55, color=BACKGROUND,
                edgecolor='white', lw=1, label='Background mortality')
        ax.barh(y, t.treatment_deaths_percent, left=t.background_deaths_percent, height=.55,
                color=TREATMENT, edgecolor='white', lw=1, label='Treatment mortality')
        span = max(total.max(), 1)
        for i, (bg, tr, tot) in enumerate(zip(t.background_deaths_percent, t.treatment_deaths_percent, total)):
            if bg >= .06 * span:
                ax.text(bg / 2, i, f'{bg:.1f}', ha='center', va='center', color='white', fontsize=7)
            if tr >= .06 * span:
                ax.text(bg + tr / 2, i, f'{tr:.1f}', ha='center', va='center', color='white', fontsize=7)
            ax.text(tot + .01 * span, i, f'{tot:.1f}%', ha='left', va='center', color=INK, fontsize=8)
        ax.set(yticks=list(y), yticklabels=labels, xlim=(0, span * 1.15), xlabel='Fish lost, % of stocked fish')
        ax.invert_yaxis()
        ax.tick_params(axis='y', length=0)
        ax.grid(False, axis='y')
        ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2)
        ax.set_title(title, loc='left', fontsize=9.5, pad=18)
        fig.savefig(path)
        plt.close(fig)
