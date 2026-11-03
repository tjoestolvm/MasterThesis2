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


def breakeven(burden, gap):
    """Smallest burden where the gap to conventional reaches zero (linear interpolation)."""
    if gap.iloc[0] <= 0:
        return 0.0
    for i in range(1, len(gap)):
        if gap.iloc[i] <= 0:
            x0, x1, y0, y1 = burden.iloc[i - 1], burden.iloc[i], gap.iloc[i - 1], gap.iloc[i]
            return float(x0 + (x1 - x0) * y0 / (y0 - y1))
    return float("nan")


def main(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(sweep, complete_cycles()), ignore_index=True)
    ref = data[data.scenario_id.eq("conventional")].set_index(["key", "burden"]).lcop_nok_per_kg_gutted
    data["gap_nok_per_kg"] = data.lcop_nok_per_kg_gutted - data.set_index(["key", "burden"]).index.map(ref)
    data.to_csv(OUT / "breakeven_runs.csv", index=False)
    complete = data.groupby(["key", "burden"]).policy_status.apply(lambda s: s.eq("harvested").all())
    table = []
    for (key, sid), g in data[data.scenario_id.ne("conventional")].groupby(["key", "scenario_id"], sort=False):
        g = g.sort_values("burden").reset_index(drop=True)
        incomplete = complete.loc[key][~complete.loc[key]]
        table.append(dict(key=key, locality_id=g.locality_id.iloc[0], production_area_code=g.production_area_code.iloc[0],
                          scenario_id=sid, gap_at_0=g.gap_nok_per_kg.iloc[0],
                          breakeven_weeks_per_year=breakeven(g.burden, g.gap_nok_per_kg),
                          censored_above=int(incomplete.index.min()) if len(incomplete) else None))
    table = pd.DataFrame(table)
    table.to_csv(OUT / "breakeven_summary.csv", index=False)
    breakeven_example(data, example_cycle(), OUT / "breakeven_example")
    for sid, g in table.groupby("scenario_id"):
        b = g.breakeven_weeks_per_year
        print(f"{sid:20s} cycles {len(g)}  break-even found {b.notna().sum()}  median {b.median():.1f}  "
              f"p10 {b.quantile(.1):.1f}  p90 {b.quantile(.9):.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Break-even treatment burden for every complete cycle.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
