"""Monte Carlo over cost uncertainty, from an existing optimisation grid (no simulation).

    python run_monte_carlo.py                 every run in config/optimisation.json
    python run_monte_carlo.py --site naveide --cycle 5

Reads outputs/optimisation/<site>/cycle_<N>/grid.csv (written by run_optimisation.py,
which also calls this step) and the settings under "cost_uncertainty" in
config/optimisation.json. Writes, in the same folder:
    monte_carlo.json        EAV quantiles, loss probabilities, how often each rule is
                            optimal and each strategy is best, per price and strategy
    monte_carlo_draws.csv   the cost multipliers of every draw and, at the default
                            price, each strategy's EAV with the fixed and the re-optimised rule
    partial_budget.json     stochastic partial budget of each strategy against open net pens
                            ("partial_budget" settings; optimisation.partial_budget)
"""
from pathlib import Path
import argparse
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.skeleton import FACTORS
from economics.parameters import load_parameters, value
from optimisation.cost_uncertainty import run as run_draws
from optimisation import partial_budget
from optimisation.policy_grid import load_settings, optima, PARAMETER_FILES

OUT = ROOT / "outputs/optimisation"


def write_monte_carlo(output, grid, settings, r):
    prices = settings["price_grid_nok_per_kg_gutted"]
    mc = settings["cost_uncertainty"]
    result, multipliers, draws = run_draws(grid, prices, r, mc, optima(grid, prices, r))
    (output / "monte_carlo.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                                             encoding="utf-8")
    p0 = str(settings["default_price_nok_per_kg_gutted"])
    table = pd.DataFrame(multipliers, columns=[f"multiplier_{f}" for f in FACTORS])
    table.insert(0, "draw", range(1, len(table) + 1))
    for sid, d in draws[p0].items():
        table[f"eav_fixed_{sid}"] = d["fixed"].round(3)
        table[f"eav_reoptimised_{sid}"] = d["reoptimised"].round(3)
    table.to_csv(output / "monte_carlo_draws.csv", index=False)
    return result


def write_partial_budget(output, grid, settings, r):
    prices = settings["price_grid_nok_per_kg_gutted"]
    result = partial_budget.run(grid, prices, r, settings["partial_budget"], optima(grid, prices, r))
    (output / "partial_budget.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site")
    parser.add_argument("--cycle", type=int)
    args = parser.parse_args()
    settings = load_settings(ROOT)
    r = value(load_parameters(*(ROOT / p for p in PARAMETER_FILES)), "discount_rate_real_annual")
    runs = [(args.site, args.cycle)] if args.site else [tuple(x) for x in settings["runs"]]
    for site_key, cycle_id in runs:
        output = OUT / site_key / f"cycle_{cycle_id}"
        grid = pd.read_csv(output / "grid.csv")
        result = write_monte_carlo(output, grid, settings, r)
        budget = write_partial_budget(output, grid, settings, r)
        p0 = str(settings["default_price_nok_per_kg_gutted"])
        print(f"{site_key}, cycle {cycle_id}: {settings['cost_uncertainty']['draws']} draws")
        for sid, s in result["summary"][p0].items():
            if s:
                print(f"  {sid:28s} EAV at {p0} NOK/kg, fixed rule: median {s['fixed']['p50']:.1f}, "
                      f"90% interval {s['fixed']['p5']:.1f} to {s['fixed']['p95']:.1f}, P(loss) {s['p_loss_fixed']:.1%}, "
                      f"P(best strategy) {s['p_best_strategy']:.1%}")
        pb = str(settings["partial_budget"]["default_price_nok_per_kg_gutted"])
        for sid, s in (budget["summary"][pb] or {}).items():
            if s:
                print(f"  {sid:28s} vs open at {pb} NOK/kg: dEAV median {s['deav']['p50']:.1f}, "
                      f"90% interval {s['deav']['p5']:.1f} to {s['deav']['p95']:.1f}, P(better) {s['p_better']:.1%}")


if __name__ == "__main__":
    main()
