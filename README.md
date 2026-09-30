<<<<<<< HEAD
# Naveide conventional model v0.2

Weekly biological baseline model for locality 11611 Naveide.

## What changed in v0.2
- Detects multiple observed active production periods from `is_fallow`.
- Classifies cycles as complete only when preceded and followed by reported fallowing.
- Runs the same model independently for every complete cycle, resetting to the configured stocking state each cycle.
- Preserves actual reported fallowing dates and shades those periods in whole-timeline plots.
- Produces a cycle summary comparing the model stop/5 kg date with the observed start of fallowing.
- Removes isolated blank duplicate week rows in the supplied export by retaining the more informative duplicate.

## Baseline assumptions
- 8 active cages, 60,806 m3 each
- 690,000 fish at 100 g
- 200,000 fish/cage maximum
- 25 kg/m3 cage density maximum
- site MAB 3,120 t
- TGC 2.5; observed weekly Naveide temperature, capped at 14 C in v0.x
- FCR 1.25
- background mortality assumption: 10% over 78 weeks, distributed with a smooth U-shaped weekly hazard
- 5 kg harvest trigger
- treatment coverage parsed from whole site / number of cages / parts of site

## Run
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_model.py
```

Outputs:
- `outputs/simulation_results_all_cycles.csv`
- `outputs/cycle_summary.csv`
- `outputs/weight_all_cycles_with_fallow.png`
- `outputs/biomass_all_cycles_with_fallow.png`
- `outputs/model_vs_observed_fallow.png`

Important: v0.2 treats each detected cycle as an independent replay using the same initial stocking assumption. It does not yet infer actual smolt release dates, multiple cohorts, partial harvests, treatment mortality, disease, or actual biomass per cage.
=======
# MasterThesis2
Site-specific biological and economic modelling of salmon production systems for master thesis.
>>>>>>> 7fb4585b1acf1668aef597a087cc49db6435d301
