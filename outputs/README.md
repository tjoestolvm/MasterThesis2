# Current outputs (kombo 2)

- `optimisation/<site>/cycle_<N>/`: EAV optimisation of the harvest and transfer rule, written by `python run_optimisation.py`. `grid.csv` holds every rule on the grid, `report_data.json` the optimal rules and their weekly details, and `run_manifest.json` the status, settings and input hashes.
  kombo 3 adds `monte_carlo.json` and `monte_carlo_draws.csv` (cost uncertainty, `python run_monte_carlo.py`) and runs Naveide cycle 5 only.
- `economics/economic_report.html`: interactive report built from those results by `python run_economic_report.py`, with cost sliders, lice treatments and Monte Carlo.

Results made with the Skretting 2012 table and constant FCR (`comparisons/`, `diagnostics/growth_plausibility/`) were removed because they do not match the current growth and feed model. Run `python run_harvest_comparison.py --site <site> --cycle <N>` or `python run_growth_plausibility.py` to regenerate them with the current engine. See `../ENDRINGER_FRA_KOMBO.md` for the changes from Kombo.
