"""Economic comparison outputs: one table, one figure, a parameter register and a report."""
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scenarios.figures import STYLE, STRATEGIES, WIDTH, INK, MUTED
from .cashflows import CATEGORIES

LABELS = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "harvest": "Harvest and slaughter",
          "other_operating": "Other operating", "labour": "Labour", "infrastructure_capital": "Infrastructure capital",
          "infrastructure_operation": "Maintenance and energy", "licence": "Licence capacity (MTB)",
          "transfer": "Transfer (phase 1 to 2)"}
# Validated categorical palette, fixed order (adjacent pairs pass CVD separation).
COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#4a3aa7', '#e34948', '#8a8780', '#0b6e74']


def parameter_register(params):
    return pd.DataFrame([dict(parameter=p.name, value=p.value, unit=p.unit, status=p.status, source=p.source)
                         for p in params.values()])


def cost_figure(summary, prices, title, path):
    """Levelised cost per kg gutted by category; price scenarios as reference lines."""
    order = [k for k in STRATEGIES if k in set(summary.scenario_id)]
    t = summary.set_index("scenario_id").loc[order]
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, .55 * len(t) + 1.6))
        left = pd.Series(0.0, index=t.index)
        for category, color in zip(CATEGORIES, COLORS):
            values = t[f"lcop_{category}"].fillna(0)
            ax.barh(range(len(t)), values, left=left, height=.55, color=color,
                    edgecolor='white', lw=1, label=LABELS[category])
            left += values
        for i, total in enumerate(t.lcop_nok_per_kg_gutted):
            ax.text(total if pd.notna(total) else 0, i, f'  {total:.1f}' if pd.notna(total) else '  not harvested',
                    va='center', ha='left', fontsize=8, color=INK)
        for price in prices:
            ax.axvline(price, color=MUTED, ls=':', lw=.9)
            ax.annotate(f'{price:g}', (price, 1), xycoords=('data', 'axes fraction'), xytext=(0, 2),
                        textcoords='offset points', ha='center', va='bottom', fontsize=7, color=MUTED)
        ax.set(yticks=range(len(t)), yticklabels=[STRATEGIES[k][0] for k in order],
               xlabel='Levelised production cost, NOK per kg gutted (dotted: price scenarios)')
        ax.set_xlim(0, max(left.max(), max(prices, default=0)) * 1.12)
        ax.invert_yaxis()
        ax.tick_params(axis='y', length=0)
        ax.grid(False, axis='y')
        ax.legend(loc='upper left', bbox_to_anchor=(0, -.11 - .3 / len(t)), ncol=3)
        ax.set_title(title, loc='left', fontsize=9.5, pad=14)
        fig.savefig(path)
        plt.close(fig)


def sensitivity_figure(sensitivity, title, path):
    """LCOP per strategy for the base case and each one-at-a-time case."""
    cases = list(dict.fromkeys(sensitivity.case))
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, .38 * len(cases) + 1.5))
        present = [k for k in STRATEGIES if k in set(sensitivity.scenario_id)]
        for i, scenario_id in enumerate(present):
            label, color, _ = STRATEGIES[scenario_id]
            g = sensitivity.loc[sensitivity.scenario_id.eq(scenario_id)].set_index("case").reindex(cases)
            # Small vertical offsets keep equal costs visible.
            offset = (i - (len(present) - 1) / 2) * .14
            if g.lcop_nok_per_kg_gutted.notna().any():
                ax.plot(g.lcop_nok_per_kg_gutted, [y + offset for y in range(len(cases))], 'o', color=color, ms=5.5,
                        mec='white', mew=.8, label=label, zorder=3)
        ax.set(yticks=range(len(cases)), yticklabels=cases, xlabel='Levelised production cost, NOK per kg gutted')
        ax.axhspan(-.5, .5, color='#f1f0ec', zorder=0)
        ax.invert_yaxis()
        ax.tick_params(axis='y', length=0)
        ax.grid(False, axis='y')
        ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=4, handletextpad=.2, columnspacing=1)
        ax.set_title(title, loc='left', fontsize=9.5, pad=20)
        fig.savefig(path)
        plt.close(fig)


def write_report(summary, register, params_text, title, output, sensitivity=None):
    assumptions = register.loc[register.status.isin(["assumption", "scenario"]), "parameter"].tolist()
    eav = [c for c in summary.columns if c.startswith("eav_")]
    shown = summary[["scenario_id", "status", "cycle_weeks", "gutted_t_per_year", "live_t_per_mtb_tonne_year",
                     "protected_mtb_tonne_years", "unntak_eligible", "lcop_nok_per_kg_gutted", *eav]]

    def md(frame):
        cells = lambda x: '—' if pd.isna(x) else (f'{x:,.2f}' if isinstance(x, float) else str(x))
        return '\n'.join(['| ' + ' | '.join(frame.columns) + ' |', '| ' + ' | '.join(['---'] * len(frame.columns)) + ' |',
                          *['| ' + ' | '.join(cells(x) for x in row) + ' |' for row in frame.itertuples(index=False)]])
    lines = [f'# {title}: economic comparison', '',
             'Levelised production cost (LCOP) = present value of all costs / present value of gutted kg over one '
             'repeating cycle (stocking, production, fallow). EAV = equivalent annual profit at each price scenario. '
             'Licence capacity (MTB) is charged at price x discount rate per tonne-year of standing biomass; '
             'live_t_per_mtb_tonne_year = live harvest per tonne-year of standing biomass. '
             'cycle_weeks = weeks from stocking through the last fallow week (both phases for staged cohorts); '
             'output and EAV are per year of that cycle. '
             'protected_mtb_tonne_years = red-area capacity used in closed units (no MTB charge). '
             'unntak_eligible = meets the § 12 treatment and lice criteria (lice by proxy). '
             'Prices are scenarios, not forecasts.', '',
             md(shown), '', '![Cost breakdown](cost_breakdown.png)', '',
             *([] if sensitivity is None else [
                 '## Sensitivity (one parameter at a time)', '',
                 md(sensitivity.pivot_table(index='case', columns='scenario_id', values='lcop_nok_per_kg_gutted', sort=False)
                    .reset_index().rename(columns={'case': 'LCOP, NOK/kg gutted'})), '',
                 '![Sensitivity](sensitivity.png)', '', 'Cases are defined in `config/economics/sensitivity.json`; '
                 'full results including EAV in `sensitivity.csv`.', '']),
             f'Parameters labelled assumption or scenario: {", ".join(assumptions) if assumptions else "none"}.',
             'Full register with sources: `parameters.csv`. Weekly cash flows: `details/weekly_cashflows.csv`.',
             '', params_text]
    (output / 'REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
