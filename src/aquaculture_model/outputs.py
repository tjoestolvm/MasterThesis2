"""Stable output locations and explicit placement of generated supporting files."""
from pathlib import Path

# Per-site subfolders, named by the config/sites.json key.
COMPARISONS = Path('outputs/comparisons')
STRATEGY_DIAGNOSTICS = Path('outputs/diagnostics/strategies')
HISTORICAL = Path('outputs/diagnostics/historical')
LOCALITIES = Path('outputs/diagnostics/localities')
GROWTH = Path('outputs/diagnostics/growth_plausibility')

DETAIL_FILES = {
    'operational': ('transfer_events.csv','weekly_results.csv','cage_results.csv','harvest_events.csv',
                    'treatment_schedule_audit.csv','excluded_cycles.csv'),
    'strategies': ('weekly_results.csv','comparison_deltas.csv','treatment_schedule_audit.csv',
                   'excluded_cycles.csv','temperature_comparison.png','treatment_mortality.png'),
    'historical': ('simulation_results_all_cycles.csv','detected_cycles.csv','model_config.json',
                   'weight_all_cycles_with_fallow.png','biomass_all_cycles_with_fallow.png','harvest_timing_error.png'),
    'localities': ('cycle_diagnostics.csv','simulation_results.csv','cycle_summary.csv','model_configs.json','import_manifest.csv'),
    'growth': ('cycle_results.csv','weekly_growth.csv','benchmark_config.json','endpoint_weights.png','timing_crossings.png'),
}


def organise_output(output, kind):
    """Replace only named generated artifacts; preserve all other user files."""
    output = Path(output).resolve()
    detail = output / 'details'
    detail.mkdir(parents=True, exist_ok=True)
    for name in DETAIL_FILES[kind]:
        source = output / name
        target = detail / name
        # Do not follow redirected paths outside the requested result directory.
        if not source.resolve().is_relative_to(output) or not target.resolve().is_relative_to(output):
            raise ValueError('Output artifact resolves outside its result directory')
        if source.is_file():
            source.replace(target)
