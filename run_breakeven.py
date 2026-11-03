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
from aquaculture_model.treatments import NATIONAL_AVERAGE
from production_strategies.submerged import INTERVENTION_FIELDS
from scenarios.runner import compare
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value
from economics.cashflows import ledger, evaluate
from run_all import PARAMETER_FILES, MAX_EXTENSION_WEEKS, load_cycles, model_inputs, plant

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
        active["intervention_count"] = 0
        for field in INTERVENTION_FIELDS:
            active[field] = ""
        chosen = active.date.isin(weeks)
        active.loc[chosen, ["intervention_count", "intervention_methods", "intervention_notes"]] = [
            1, NATIONAL_AVERAGE, NATIONAL_AVERAGE]
        return active
    return apply


def simulate(inputs, schedule, params, po):
    """LCOP and its items per strategy with the treatment records set by `schedule`; also the weekly biology."""
    cfg, strategies, site, profile, cycle_id = inputs
    summary, weekly, _, _ = compare(site, profile, cfg, strategies, cycle_id=cycle_id,
                                    max_extension_weeks=MAX_EXTENSION_WEEKS, schedule=schedule)
    rows = economic_input(weekly, summary, strategies)
    status = summary.set_index("scenario_id").policy_status
    results = []
    for s in strategies:
        g = rows.loc[rows.scenario_id.eq(s.scenario_id)]
        book = ledger(g, plant(s, cfg), params, value(params, "fallow_weeks"),
                      value(params, f"red_area_capacity_cut_share.po{po}"))
        results.append(dict(scenario_id=s.scenario_id, policy_status=status[s.scenario_id],
                            treatment_weeks=int(g.treatment_count.gt(0).sum()), **evaluate(book, params)))
    return pd.DataFrame(results), weekly


def sweep(row):
    """All burdens for one cycle."""
    row = pd.Series(row)
    inputs = model_inputs(row)
    profile = inputs[3]
    params, po = load_parameters(*PARAMETER_FILES), int(row.production_area_code)
    base, weekly = simulate(inputs, synthetic([]), params, po)
    window = weekly.loc[weekly.scenario_id.eq("conventional"), "date"]
    density = weekly_density(profile, pd.DatetimeIndex(window)).sort_values(ascending=False, kind="stable")
    out = []
    for n in BURDENS:
        k = round(n * len(window) / 52)
        result = base if n == 0 else simulate(inputs, synthetic(list(density.index[:k])), params, po)[0]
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


def example_figure(data, key, path):
    """Cost per kg against treatment weeks per year for one cycle, one panel per strategy group."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scenarios.figures import STYLE, GROUPS, WIDTH, line
    g = data[data.key.eq(key)]
    conv = g[g.scenario_id.eq("conventional")].sort_values("burden")
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, len(GROUPS), figsize=(WIDTH, 2.6), sharey=True)
        for ax, (title, ids) in zip(axes, GROUPS.items()):
            ax.plot(conv.burden, conv.lcop_nok_per_kg_gutted, **line("conventional"))
            for sid in ids:
                s = g[g.scenario_id.eq(sid)].sort_values("burden")
                ax.plot(s.burden, s.lcop_nok_per_kg_gutted, **line(sid))
            ax.set_title(title)
            ax.set_xlim(0, 30)
            ax.set_xlabel("Treatment weeks per year")
            ax.legend(loc="upper left", fontsize=7)
        axes[0].set_ylabel("Production cost (NOK per kg gutted)")
        fig.tight_layout()
        fig.savefig(path)
        fig.savefig(path.with_suffix(".pdf"))
        plt.close(fig)


def main(workers):
    OUT.mkdir(parents=True, exist_ok=True)
    excluded = set(pd.read_csv(ROOT / "outputs/all_cycles/excluded.csv").key)
    cycles = [r._asdict() for r in load_cycles().itertuples(index=False) if r.key not in excluded]
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(sweep, cycles), ignore_index=True)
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
    # Same example cycle as the results figures: median conventional cost with the reported treatments
    history = pd.read_csv(ROOT / "outputs/all_cycles/summary.csv")
    conv = (history[history.scenario_id.eq("conventional") & history.key.isin(data.key)]
            .set_index("key").lcop_nok_per_kg_gutted.sort_values())
    example_figure(data, conv.index[len(conv) // 2], OUT / "breakeven_example.png")
    for sid, g in table.groupby("scenario_id"):
        b = g.breakeven_weeks_per_year
        print(f"{sid:20s} cycles {len(g)}  break-even found {b.notna().sum()}  median {b.median():.1f}  "
              f"p10 {b.quantile(.1):.1f}  p90 {b.quantile(.9):.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Break-even treatment burden for every complete cycle.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
