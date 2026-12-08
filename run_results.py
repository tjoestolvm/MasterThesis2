"""Results for the thesis from the model runs: site-level dataset, LaTeX tables and figures.

Reads results/simulation/runs/ (run_all.py, run_breakeven.py, run_sensitivity.py, run_assumption_sensitivity.py), the Chapter 5
site predictions (results/regression/data/, stage1/simple/regression.R) and the Chapter 5 site panel
(stage1/simple/site_year.csv). Writes to results/simulation/:
  cycle_results.csv   one row per complete cycle: site conditions, cost gaps and levels by strategy
  site_results.csv    one row per site (mean over its cycles): the unit of analysis in the thesis
  winner_stability.csv one row per pair of consecutive cycles at a site: cheapest system in each and the cost of
                      choosing from the earlier cycle
  first_treatment_generations.csv  one row per complete cycle: louse generations (and weeks) from stocking to the
                      first reported treatment under conventional production (context.generations_to_first_treatment)
  results_report.pdf  the tables and figures above in one PDF, for reading without LaTeX (needs pdflatex)
  economics/          the economic sensitivity analysis (run_sensitivity.py): tables/, figures/, the site-level
                      data (gaps per case, switching values, investment x burden map) and sensitivity_report.pdf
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
from results import sites, tables, figures, sensitivity, report, context
from run_all import (RUNS, EXAMPLE_CYCLE, EXAMPLE_CYCLES, PARAMETER_FILES, PLAUSIBLE_EXTENSION_WEEKS, SITE_WEEKS,
                     complete_cycles, load_cycles)
from run_sensitivity import SENSITIVITY, ECONOMICS, ECONOMICS_RUNS
from economics.parameters import load_parameters
from aquaculture_model import ModelConfig
from economics.sensitivity import load_spec

OUT = ROOT / "results/simulation"
TABLES, FIGURES = OUT / "tables", OUT / "figures"
REGRESSION = ROOT / "results/regression/data"
SITE_YEAR = ROOT / "stage1/simple/site_year.csv"


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    summary = sites.load_summary(RUNS, {c["key"] for c in complete_cycles()})
    breakeven = pd.read_csv(RUNS / "breakeven_summary.csv")
    breakeven_runs = pd.read_csv(RUNS / "breakeven_runs.csv")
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
    pairs = sites.winner_stability(cycles)
    pairs.to_csv(OUT / "winner_stability.csv", index=False)
    tables.winner_stability(site, pairs, TABLES / "winner_stability.tex")
    tables.winner_transitions(pairs, TABLES / "winner_transitions.tex")
    figures.winner_stability(site, pairs, FIGURES / "winner_stability")
    print(f"Winner changes in {pairs.changed.mean():.0%} of {len(pairs)} pairs of consecutive cycles; cost of choosing "
          f"from the earlier cycle {pairs.cost_previous.mean():.2f} NOK/kg (fixed best {pairs.cost_fixed.mean():.2f})")
    fits = tables.site_regression(site, TABLES / "site_regression.tex")
    scores = tables.decision_rules(site, thresholds, TABLES / "decision_rules.tex")
    tables.eav_by_price(site, TABLES / "eav_by_price.tex")
    tables.breakeven_table(site, national, parameters, sites.sweep_reach(breakeven_runs), TABLES / "breakeven.tex")
    sensitivity_results(site, cycles, national, breakeven_runs, summary)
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
    figures.breakeven_example(breakeven_runs, EXAMPLE_CYCLE, FIGURES / "breakeven_example")
    context_results(site, cycles)
    report.build("Simulation results", sorted(TABLES.glob("*.tex")), sorted(FIGURES.glob("*.png")), OUT / "results_report.pdf")


def context_results(site, cycles):
    """Variation within and between production areas, temperature by depth over the year, the treatment season
    and modelled against observed cycle length."""
    variance = context.area_variance(site)
    temperature = context.temperature_by_week(RUNS, cycles)
    season = context.treatment_season(SITE_WEEKS, site)
    season_area = context.treatment_season_by_area(SITE_WEEKS, site)
    summary_all, observed = pd.read_csv(RUNS / "summary.csv"), load_cycles()
    by_strategy = pd.concat([context.cycle_validation(summary_all, observed, set(cycles.index), s) for s in sites.STRATEGIES],
                            ignore_index=True)
    validation = by_strategy[by_strategy.scenario_id.eq("conventional")]
    variance.to_csv(OUT / "area_variance.csv", index=False)
    temperature.to_csv(OUT / "temperature_by_week.csv", index=False)
    season.to_csv(OUT / "treatment_season.csv", index=False)
    season_area.to_csv(OUT / "treatment_season_by_area.csv", index=False)
    validation.to_csv(OUT / "cycle_validation.csv", index=False)
    generations = context.generations_to_first_treatment(RUNS, cycles, ModelConfig())
    generations.to_csv(OUT / "first_treatment_generations.csv", index=False)
    print(f"Louse generations from stocking to the first reported treatment (conventional): median "
          f"{generations.generations_to_first_treatment.median():.2f} over {generations.generations_to_first_treatment.notna().sum()} "
          f"of {len(generations)} cycles (the others have no reported treatment)")
    by_strategy.to_csv(OUT / "cycle_validation_by_strategy.csv", index=False)
    figures.area_gaps(site, variance, FIGURES / "area_gaps")
    figures.area_gaps(site, variance, FIGURES / "area_gaps_post_smolt",
                      ["sc_1kg_open", "sc_2kg_open", "sc_1kg_submerged", "sc_2kg_submerged"])
    figures.temperature_by_depth(temperature, FIGURES / "temperature_by_depth")
    figures.treatment_season(season, FIGURES / "treatment_season")
    national = season_area.groupby("week").apply(lambda g: pd.Series({"share_treated": (g.share_treated * g.site_weeks).sum() / g.site_weeks.sum()}),
                                                 include_groups=False).reset_index()
    figures.treatment_season_by_area(season_area, national, FIGURES / "treatment_season_by_area")
    figures.cycle_validation(validation, FIGURES / "cycle_validation", PLAUSIBLE_EXTENSION_WEEKS)
    figures.cycle_validation_cheapest(validation, cycles, FIGURES / "cycle_validation_cheapest", PLAUSIBLE_EXTENSION_WEEKS)
    for name, pair in figures.VALIDATION_PAIRS.items():
        figures.cycle_validation_pair(by_strategy, pair, FIGURES / name, PLAUSIBLE_EXTENSION_WEEKS)
    print("Variance of the cost gap between production areas:",
          variance.set_index("scenario_id").between_share.round(2).to_dict())


def sensitivity_results(site, cycles, national, breakeven_runs, cycle_summary):
    """Main-assumption cases and price factors, switching values and the investment x treatment-burden map."""
    spec, params = load_spec(SENSITIVITY), load_parameters(*PARAMETER_FILES)
    tables_dir, figures_dir = ECONOMICS / "tables", ECONOMICS / "figures"
    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    runs = pd.read_csv(ECONOMICS_RUNS / "sensitivity.csv")
    switching = pd.read_csv(ECONOMICS_RUNS / "sensitivity_switching.csv")
    gaps = sensitivity.site_case_gaps(pd.read_csv(RUNS / "assumption_cases.csv"), cycles)
    be = sensitivity.site_case_breakeven(pd.read_csv(RUNS / "assumption_breakeven.csv"), cycles)
    cases = sensitivity.case_summary(gaps, be, spec)
    site_sw = sensitivity.site_switching(switching, cycles, spec, params)
    summary = sensitivity.switching_summary(site_sw, spec, params)
    grid = sensitivity.investment_burden_map(breakeven_runs, switching, runs, cycles)
    gaps.to_csv(ECONOMICS / "sensitivity_site_gaps.csv")
    be.to_csv(ECONOMICS / "sensitivity_site_breakeven.csv")
    cases.to_csv(ECONOMICS / "sensitivity_cases.csv", index=False)
    site_sw.to_csv(ECONOMICS / "sensitivity_site_switching.csv", index=False)
    summary.to_csv(ECONOMICS / "sensitivity_switching_summary.csv", index=False)
    grid.to_csv(ECONOMICS / "sensitivity_investment_burden.csv", index=False)
    components = pd.read_csv(ECONOMICS_RUNS / "cost_components.csv")
    tables.strategy_accounts(components[components.key.isin(cycles.index)], cycle_summary, tables_dir / "strategy_accounts.tex")
    tables.sensitivity_factors(spec, params, tables_dir / "sensitivity_factors.tex", tables_dir / "sensitivity_basis.tex")
    note = ("Break-even: treatment weeks per year at which the strategy costs the same as conventional production "
            "(median across sites; none = most sites have no break-even within the sweep). Rank: rank correlation "
            "(Spearman) of the sites' cost differences with the base case. In a biological case the strategies the "
            "change does not concern keep their base result.")
    tables.assumption_cases(cases, ["submerged", "semi_closed"], tables_dir / "sensitivity_cases.tex",
                            "Sensitivity of the comparison to the main assumptions and to prices, one at a time: share of "
                            "sites where the strategy is cheaper than conventional production and its break-even burden. " + note)
    tables.assumption_cases(cases, ["sc_1kg_open", "sc_2kg_open", "sc_1kg_submerged", "sc_2kg_submerged"],
                            tables_dir / "sensitivity_cases_staged.tex",
                            "Sensitivity of the comparison for the staged strategies, as for the single systems. " + note)
    tables.assumption_gaps(cases, tables_dir / "sensitivity_gaps.tex")
    tables.switching_values(summary, spec, params, tables_dir / "switching_values.tex")
    figures.assumption_cases(cases, figures_dir / "sensitivity_cases")
    figures.investment_burden_map(grid, national, figures_dir / "investment_burden_map")
    ranking = sites.site_ranking(site)
    ranking.to_csv(ECONOMICS / "site_ranking.csv")
    figures.site_ranking(ranking, figures_dir / "site_ranking")
    gain = sites.switching_gain(site)
    gain.to_csv(ECONOMICS / "switching_gain.csv")
    figures.switching_gain(gain, figures_dir / "switching_gain")
    figures.switch_or_stay(site, gain, figures_dir / "switch_or_stay")
    order = ["strategy_accounts", "sensitivity_factors", "sensitivity_basis", "sensitivity_cases", "sensitivity_cases_staged",
             "sensitivity_gaps", "switching_values"]
    report.build("Economic results: strategy accounts and sensitivity analysis", [tables_dir / f"{n}.tex" for n in order],
                 [figures_dir / f"{n}.png" for n in ("site_ranking", "switching_gain", "switch_or_stay", "sensitivity_cases", "investment_burden_map")],
                 ECONOMICS / "sensitivity_report.pdf")


if __name__ == "__main__":
    main()
