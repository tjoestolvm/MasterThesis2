"""Results for the thesis from the model runs: site-level dataset, LaTeX tables and figures.

Reads results/simulation/runs/ (run_all.py, run_breakeven.py, run_removal_sensitivity.py), the Chapter 5
site predictions (results/regression/data/, stage1/simple/regression.R) and the Chapter 5 site panel
(stage1/simple/site_year.csv). Writes to results/simulation/:
  cycle_results.csv   one row per complete cycle: site conditions, cost gaps and levels by strategy
  site_results.csv    one row per site (mean over its cycles): the unit of analysis in the thesis
  tables/*.tex        the result tables (suggested caption as a comment on the first line)
  figures/*.pdf|png   the result figures
See results/README.md for what each table and figure shows.

    python run_results.py
"""
from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from results import sites, tables, figures
from run_all import RUNS, EXAMPLE_CYCLE, EXAMPLE_CYCLES, complete_cycles

OUT = ROOT / "results/simulation"
TABLES, FIGURES = OUT / "tables", OUT / "figures"
REGRESSION = ROOT / "results/regression/data"
SITE_YEAR = ROOT / "stage1/simple/site_year.csv"


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    summary = sites.load_summary(RUNS, {c["key"] for c in complete_cycles()})
    breakeven = pd.read_csv(RUNS / "breakeven_summary.csv")
    site_year = pd.read_csv(SITE_YEAR)
    positions = site_year.groupby("site_nr")[["lat", "lon"]].mean().rename_axis("locality_id")
    predictions = pd.read_csv(REGRESSION / "site_predictions.csv").set_index("site_nr").rename_axis("locality_id")
    parameters = pd.read_csv(REGRESSION / "prediction_parameters.csv")
    national = sites.national_burden(site_year)

    cycles = sites.cycle_results(summary)
    site = sites.site_results(cycles, breakeven, positions, predictions)
    cycles.to_csv(OUT / "cycle_results.csv")
    site.to_csv(OUT / "site_results.csv")
    print(f"Cycles: {len(cycles)}; sites: {len(site)}; cycles per site: {site.cycles.value_counts().sort_index().to_dict()}")
    print("Cheapest of conventional / submerged / semi-closed:", site.cheapest.value_counts(normalize=True).round(2).to_dict())

    thresholds = {a: site[f"breakeven_{a}"].median() for a in sites.SINGLE}
    tables.sample_by_area(site, cycles, TABLES / "sample_by_area.tex")
    tables.results_by_area(site, TABLES / "results_by_area.tex")
    tables.cycle_accounts(summary, EXAMPLE_CYCLE, TABLES / "cycle_accounts.tex")
    tables.main_results(site, TABLES / "main_results.tex")
    tables.cheapest_by_region(site, TABLES / "cheapest_by_region.tex")
    fits = tables.site_regression(site, TABLES / "site_regression.tex")
    scores = tables.decision_rules(site, thresholds, TABLES / "decision_rules.tex")
    tables.eav_by_price(site, TABLES / "eav_by_price.tex")
    tables.breakeven_table(site, national, parameters, TABLES / "breakeven.tex")
    tables.sensitivity(site, cycles, pd.read_csv(RUNS / "sensitivity.csv"), pd.read_csv(RUNS / "removal_rule.csv"),
                       TABLES / "sensitivity.tex")
    print("Regression R2:", {a: round(f.rsquared, 2) for a, f in fits.items()})
    print(scores.round(2).to_string())

    for name, key in EXAMPLE_CYCLES.items():
        c = summary.loc[summary.key.eq(key)].iloc[0]
        figures.example_cycle(pd.read_csv(RUNS / "cycles" / key / "weekly_results.csv"), FIGURES / name,
                              title=f"{c.locality_name} ({c.locality_id}), production area {c.production_area_code}, stocked {c.stocked:%d %b %Y}",
                              observed_fallow=c.observed_fallow_start)
    figures.gap_distribution(site, FIGURES / "gap_distribution")
    figures.temperature_growth(site, FIGURES / "temperature_growth")
    figures.burden_and_exposure(site, FIGURES / "burden_and_exposure")
    figures.decision_map(site, FIGURES / "decision_map")
    figures.maps(site, FIGURES / "maps")
    figures.breakeven(site, national, FIGURES / "breakeven")
    figures.breakeven_example(pd.read_csv(RUNS / "breakeven_runs.csv"), EXAMPLE_CYCLE, FIGURES / "breakeven_example")


if __name__ == "__main__":
    main()
