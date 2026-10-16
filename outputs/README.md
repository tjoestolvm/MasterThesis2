# Current outputs (kombo 2)

- `optimisation/<site>/cycle_<N>/`: EAV optimisation of the harvest and transfer rule, written by `python run_optimisation.py`. `grid.csv` holds every rule on the grid, `report_data.json` the optimal rules and their weekly details, and `run_manifest.json` the status, settings and input hashes.
  kombo 3 added `monte_carlo.json` and `monte_carlo_draws.csv` (cost uncertainty, `python run_monte_carlo.py`). kombo 4 runs all eight site-cycles and stores each admissible rule's economic skeleton, so the report can change capex per technology, economic lives and the discount rate. Folders `cycle_<N>_<plan>` are scenarios with a user treatment plan (`run_optimisation.py --treatments`).
- `economics/economic_report.html`: interactive report built from those results by `python run_economic_report.py`, with cost sliders, lice treatments and Monte Carlo.
- `economics/stage1_report.html`: the stage 1 regression (formula, estimates, calculator), built by `python run_stage1_report.py`.

Results made with the Skretting 2012 table and constant FCR (`comparisons/`, `diagnostics/growth_plausibility/`) were removed because they do not match the current growth and feed model. Run `python run_harvest_comparison.py --site <site> --cycle <N>` or `python run_growth_plausibility.py` to regenerate them with the current engine. See `../ENDRINGER_FRA_KOMBO.md` for the changes from Kombo.
