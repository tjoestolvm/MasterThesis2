# Current outputs

Results are organised as `comparisons/<site>/cycle_<N>/`: [Naveide cycle 5](comparisons/naveide/cycle_5/REPORT.md), [Kåholmen cycle 4](comparisons/kaholmen/cycle_4/REPORT.md), [Kåholmen cycle 5](comparisons/kaholmen/cycle_5/REPORT.md). All use Skretting 2012.

Two tables: `comparison_summary.csv`, `assumptions.csv`.
Three charts: `growth_and_temperature.png`, `biomass_and_harvest.png`, `cohort_outcomes.png`.
`details/` contains weekly/cage, treatment, harvest, transfer and exclusion audits.
`run_manifest.json` records configuration, input hashes and run completion.

Run `python run_harvest_comparison.py --site <site> --cycle <N>` to replace a result folder. Superseded engine results and diagnostic plots were removed; optional diagnostic runners can regenerate results with the current engine. A completed run can contain an infeasible scenario: check policy_status and remaining fish before comparing yield.
