"""Shared figure style and strategy styles; plotting only, no model logic.

Sized for an A4 text width (6.3 in) at 300 dpi. Colour shows what holds the fish after
transfer (open net, submerged cage, semi-closed unit); line style shows the transfer weight of
the staged strategies (solid 1 kg, dashed 2 kg). Conventional is the baseline and is drawn as a
thin grey reference where other strategies share its colour.
"""
import matplotlib
matplotlib.use('Agg')

WIDTH = 6.3
INK, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'
OPEN, SUBMERGED, CLOSED, REFERENCE = '#2b2b29', '#2a78d6', '#1baf7a', '#9a9893'
DASHED = (0, (4, 2))
# scenario_id: (short label, colour, line style); drawing order is the dict order.
STRATEGIES = {
    'conventional': ('Conventional', OPEN, '-'),
    'submerged': ('Sub', SUBMERGED, '-'),
    'semi_closed': ('SC', CLOSED, '-'),
    'sc_1kg_open': ('SC 1 kg → Open', OPEN, '-'),
    'sc_2kg_open': ('SC 2 kg → Open', OPEN, DASHED),
    'sc_1kg_submerged': ('SC 1 kg → Sub', SUBMERGED, '-'),
    'sc_2kg_submerged': ('SC 2 kg → Sub', SUBMERGED, DASHED),
}
# Alternatives to conventional in three groups: one system for the whole cycle, and a
# semi-closed nursery followed by open or by submerged grow-out.
GROUPS = {
    'One system': ['submerged', 'semi_closed'],
    'SC nursery, then open': ['sc_1kg_open', 'sc_2kg_open'],
    'SC nursery, then submerged': ['sc_1kg_submerged', 'sc_2kg_submerged'],
}
ALTERNATIVES = [sid for ids in GROUPS.values() for sid in ids]
STYLE = {
    'font.size': 8.5, 'axes.titlesize': 9, 'axes.labelsize': 8.5, 'legend.fontsize': 8,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
    'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': .6, 'axes.axisbelow': True,
    'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight', 'figure.dpi': 100,
}


def line(scenario_id, **changes):
    """Matplotlib line keywords for a strategy; conventional as the grey reference."""
    label, colour, dash = STRATEGIES[scenario_id]
    style = dict(label=label, color=colour, linestyle=dash, lw=1.8)
    if scenario_id == 'conventional':
        style.update(color=REFERENCE, lw=1.4)
    return {**style, **changes}
