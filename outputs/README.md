# Outputs (kombo 5)

- `weekly_lice/`: fase 1, the weekly lice-treatment model (`model.json`, `coefficients.csv`, `model_selection.csv`), written by `python run_weekly_lice_model.py`.
- `forward/<site>_cycle<N>/`: fase 2, the simulated futures of the cycle (`results.npz`, `meta.json`, `run_manifest.json`), written by `python run_forward.py`.
- `economics/weekly_lice_report.html`: fase 1 report (data, model, results, Naveide example, validation).
- `economics/forward_economic_report.html`: the simulated cycle at 70, 80, 90 and 100 NOK/kg (recommended rule, heatmaps, costs, lice and mortality), written by `python run_forward_report.py`.
- `economics/forward_comparison_report.html`: the simulated cycle against the historical model (kombo 4 setup on the observed cycle), written by `python run_forward_report.py`.
- `mattilsynet/`: Mattilsynet operations plans (data download, not a result).

The kombo 4 results and reports (optimisation runs, `economic_report.html`, `stage1_report.html`) are not kept in kombo 5; they are in the `kombo 4` folder and on the `kombo-4` branch. The historical model that kombo 5 compares with is recomputed by `run_forward.py` on the same rule grid.
