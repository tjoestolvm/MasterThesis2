"""Shared figure style and strategy colours; plotting only, no model logic.

Sized for an A4 text width (6.3 in) at 300 dpi. Strategy colours are a validated
colour-blind-safe set; the staged strategy is also dashed because it shares its
trajectory with semi-closed before transfer and with conventional afterwards.
"""
import matplotlib
matplotlib.use('Agg')

WIDTH = 6.3
INK, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'
# scenario_id: (label, colour, line style); drawing order is the dict order.
STRATEGIES = {
    'conventional_matched': ('Conventional', '#2b2b29', '-'),
    'submerged': ('Submerged', '#2a78d6', '-'),
    'semi_closed': ('Semi-closed', '#1baf7a', '-'),
    'semi_closed_to_open': ('Semi-closed → open', '#eb6834', (0, (4, 2))),
}
STYLE = {
    'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5, 'legend.fontsize': 8,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
    'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': .6, 'axes.axisbelow': True,
    'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight', 'figure.dpi': 100,
}
