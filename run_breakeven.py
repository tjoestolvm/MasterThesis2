"""Break-even treatment burden: synthetic treatment schedules instead of the site's history.

For each complete cycle in outputs/all_cycles (run_all.py), the reported treatments are replaced by
N treatment weeks per year (N = 0, 2, ..., 30) of the conventional cycle. The weeks are placed where
the modelled copepodid density at 1-15 m (PreventLice) is highest. Each week holds one average
treatment: the coverage-weighted average of all reported treatment records 2024-25 (effects, coverage
and price in ModelConfig and config/economics, from data/sites/treatment_averages.json). Everything
else (temperature, growth, stocking, splitting) is site-specific, and the removal rules are those of
the historical runs: submerged keeps s + (1 - s) f of the weeks, f the freshwater share of the average
treatment; semi-closed keeps none. The break-even burden is where a strategy's LCOP equals the
conventional LCOP.

Writes outputs/breakeven/: breakeven_runs.csv, breakeven_summary.csv,
breakeven_example.png/pdf (one cycle: cost per kg against treatment weeks per year).

    python run_breakeven.py [--workers N]
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model.treatments import NATIONAL_AVERAGE, clear_treatments
from economics.parameters import load_parameters
from scenarios.results_figures import breakeven_example
from run_all import PARAMETER_FILES, complete_cycles, model_inputs, simulate, example_cycle

BURDENS = range(0, 31, 2)
OUT = ROOT / "outputs/breakeven"


def weekly_density(profile, dates):
    """Mean copepodid density at 1-15 m over the seven days of each week."""
    band = profile.loc[profile.depth.between(1, 15)].groupby("date").meanCopDensity.mean()
    return pd.Series([band.loc[d:d + pd.Timedelta(days=6)].mean() for d in dates], index=dates)


def synthetic(weeks):
    """Schedule that replaces a cycle's treatment records by one average treatment in each of `weeks`."""
    def apply(active):
        active = active.copy()
        clear_treatments(active, active.index)
        chosen = active.date.isin(weeks)
        active.loc[chosen, ["intervention_count", "intervention_methods", "intervention_notes"]] = [
            1, NATIONAL_AVERAGE, NATIONAL_AVERAGE]
        return active
    return apply


def sweep(row):
    """All burdens for one cycle."""
    row = pd.Series(row)
    inputs = model_inputs(row)
    profile = inputs[3]
    params, po = load_parameters(*PARAMETER_FILES), int(row.production_area_code)
    base, weekly = simulate(inputs, params, po, synthetic([]))
    window = weekly.loc[weekly.scenario_id.eq("conventional"), "date"]
    density = weekly_density(profile, pd.DatetimeIndex(window)).sort_values(ascending=False, kind="stable")
    out = []
    for n in BURDENS:
        k = round(n * len(window) / 52)
        result = base if n == 0 else simulate(inputs, params, po, synthetic(list(density.index[:k])))[0]
        out.append(result.assign(key=row.key, locality_id=int(row.locality_id), production_area_code=po,
                                 burden=n, scheduled_weeks=k, window_weeks=len(window)))
    return pd.concat(out, ignore_index=True)


def breakeven(g):
    """(break-even burden, censored from) for one cycle and strategy, rows sorted by burden.

    The break-even burden is the smallest burden where the cost gap to conventional reaches zero
    (linear interpolation between burdens; 0 if the strategy is cheaper without treatments).
    The comparison stops at the first burden where the strategy or conventional does not reach
    harvest within the input; if no break-even was found before, it is censored from that burden.
    Neither found nor censored: no break-even within 30 weeks per year.
    """
    previous = None
    for burden, gap, harvested in zip(g.burden, g.gap_nok_per_kg, g.both_harvested):
        if not harvested:
            return float("nan"), burden
        if gap <= 0:
            if previous is None:
                return 0.0, float("nan")
            x0, y0 = previous
            return float(x0 + (burden - x0) * y0 / (y0 - gap)), float("nan")
        previous = burden, gap
    return float("nan"), float("nan")


def summarise(data):
    """Break-even burden per cycle and alternative strategy."""
    conv = data[data.scenario_id.eq("conventional")].set_index(["key", "burden"])
    index = data.set_index(["key", "burden"]).index
    data = data.assign(gap_nok_per_kg=data.lcop_nok_per_kg_gutted - index.map(conv.lcop_nok_per_kg_gutted),
                       both_harvested=data.policy_status.eq("harvested") & (index.map(conv.policy_status) == "harvested"))
    table = []
    for (key, sid), g in data[data.scenario_id.ne("conventional")].groupby(["key", "scenario_id"], sort=False):
        g = g.sort_values("burden")
        found, censored = breakeven(g)
        table.append(dict(key=key, locality_id=g.locality_id.iloc[0], production_area_code=g.production_area_code.iloc[0],
                          scenario_id=sid, gap_at_0=g.gap_nok_per_kg.iloc[0],
                          breakeven_weeks_per_year=found, censored_from=censored))
    return data, pd.DataFrame(table)


def main(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(sweep, complete_cycles()), ignore_index=True)
    data, table = summarise(data)
    data.to_csv(OUT / "breakeven_runs.csv", index=False)
    table.to_csv(OUT / "breakeven_summary.csv", index=False)
    breakeven_example(data, example_cycle(), OUT / "breakeven_example")
    for sid, g in table.groupby("scenario_id"):
        print(f"{sid:20s} cycles {len(g)}  break-even found {g.breakeven_weeks_per_year.notna().sum()}  "
              f"censored {g.censored_from.notna().sum()}  median {g.breakeven_weeks_per_year.median():.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Break-even treatment burden for every complete cycle.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
