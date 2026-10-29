"""Break-even treatment burden: synthetic treatment schedules instead of the site's history.

For each complete cycle in outputs/all_cycles (run_all.py), the reported treatments are replaced by
N treatment weeks per year (N = 0, 2, ..., 30) of the conventional cycle. The weeks are placed where
the modelled copepodid density at 1-15 m (PreventLice) is highest. Each week holds one average
Norwegian treatment: all reported treatment records 2024-25 (BarentsWatch), with the model's effects
by method (Walde et al. 2023 growth loss, mortality and cost; in-feed and other treatments without a
biological effect, priced as medicinal) and the reported scope (whole site, or the cages treated
out of the site's NYTEK production-unit positions), coverage-weighted. Everything else
(temperature, growth, stocking) is site-specific, and the removal rules are those of the historical
runs. The break-even burden is where a strategy's LCOP equals the conventional LCOP.

Model code is not changed: the average treatment is entered as the thermal method with its
parameters replaced, in memory only.

Writes outputs/breakeven/: average_treatment.csv, breakeven_runs.csv, breakeven_summary.csv,
breakeven_example.png (one cycle: cost per kg against treatment weeks per year).
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import math
import sys
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.validation import detect_cycles
from production_strategies.submerged import INTERVENTION_FIELDS
from scenarios import runner
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value, Parameter
from economics.cashflows import ledger, evaluate
from run_all import PARAMETER_FILES, MAX_EXTENSION_WEEKS, load_cycles, model_inputs, plant
from build_site_inputs import production_units

BURDENS = range(0, 31, 2)
TREATMENTS = [ROOT / f"stage1/data/raw/barentswatch_treatments_{y}.csv" for y in (2024, 2025)]
OUT = ROOT / "outputs/breakeven"
METHOD, NOTE = "termisk behandling", "Omfang: deler av lokaliteten"  # carrier of the average treatment
CATEGORY = {"termisk behandling": "thermal", "mekanisk behandling": "mechanical",
            "ferskvannsbehandling": "freshwater"}


def national_treatment(cfg, params):
    """Coverage and coverage-weighted effects of the average reported treatment, 2024-25."""
    d = pd.concat(pd.read_csv(p, encoding="utf-8-sig") for p in TREATMENTS).drop_duplicates()
    kind = d["Type behandling"].map(CATEGORY)
    bath = d["Type behandling"].eq("badebehandling")
    kind[bath] = np.where(d.loc[bath, "Virkestoff"].eq("Hydrogenperoksid"), "hydrogen_peroxide", "medicinal")
    d = d.assign(category=kind.fillna("unresolved"))  # in-feed and other: no biological effect
    units = d.Lokalitetsnummer.map(production_units())
    whole = d.Omfang.eq("hele lokaliteten")
    q = pd.Series(np.where(whole, 1.0, (d["Antall merder"] / units).clip(upper=1)), index=d.index)
    d, q = d[q.notna() & q.gt(0)], q[q.notna() & q.gt(0)]  # scope known: whole site or cages of NYTEK positions
    c = d.category
    tgc = c.map(lambda k: getattr(cfg, f"delta_tgc_{k}", 0.0))
    p = c.map(lambda k: -math.expm1(-cfg.treatment_mortality_days * getattr(cfg, f"mortality_daily_{k}", 0.0)))
    cost = c.map(lambda k: value(params, f"treatment_cost_nok_per_kg_treated.{'medicinal' if k == 'unresolved' else k}"))
    w = q / q.sum()
    p_bar = float((w * p).sum())
    mix = c.value_counts(normalize=True)
    return dict(records=len(d), coverage=float(q.mean()), delta_tgc=float((w * tgc).sum()),
                mortality_7d=p_bar, mortality_daily=-math.log1p(-p_bar) / cfg.treatment_mortality_days,
                cost_nok_per_kg=float((w * cost).sum()), **{f"share_{k}": float(v) for k, v in mix.items()})


def weekly_density(profile, dates):
    """Mean copepodid density at 1-15 m over the seven days of each week."""
    band = profile.loc[profile.depth.between(1, 15)].groupby("date").meanCopDensity.mean()
    return pd.Series([band.loc[d:d + pd.Timedelta(days=6)].mean() for d in dates], index=dates)


def with_schedule(site, cycle, weeks):
    """Site data with the cycle's reported treatments replaced by `weeks`."""
    out = site.copy()
    inside = out.date.between(cycle.cycle_start, cycle.cycle_last_active_week)
    out.loc[inside, "intervention_count"] = 0
    for f in INTERVENTION_FIELDS:
        out.loc[inside, f] = ""
    out.loc[out.date.isin(weeks), ["intervention_count", "intervention_methods", "intervention_notes"]] = [1, METHOD, NOTE]
    return out


def simulate(inputs, weeks, params, po):
    """LCOP and its items per strategy for one schedule; also the weekly biology."""
    cfg, strategies, site, profile, cycle_id = inputs
    cycle = detect_cycles(site).set_index("cycle_id").loc[cycle_id]
    data = with_schedule(site, cycle, weeks)
    original = runner.extension_weeks  # scheduled weeks past the observed fallowing are blanked by the runner
    def extension(site_, profile_, cycle_, max_weeks):
        ext = original(site_, profile_, cycle_, max_weeks)
        ext.loc[ext.date.isin(weeks), ["intervention_count", "intervention_methods", "intervention_notes"]] = [1, METHOD, NOTE]
        return ext
    runner.extension_weeks = extension
    try:
        summary, weekly, _, _ = runner.compare(data, profile, cfg, strategies, operational=True, cycle_id=cycle_id,
                                               max_extension_weeks=MAX_EXTENSION_WEEKS)
    finally:
        runner.extension_weeks = original
    rows = economic_input(weekly, summary, strategies, cfg)
    status = summary.set_index("scenario_id").policy_status
    results = []
    for s in strategies:
        g = rows.loc[rows.scenario_id.eq(s.scenario_id)]
        book = ledger(g, plant(s, cfg), params, value(params, "fallow_weeks"),
                      value(params, f"red_area_capacity_cut_share.po{po}"))
        results.append(dict(scenario_id=s.scenario_id, policy_status=status[s.scenario_id],
                            treatment_weeks=int(g.treatment_count.gt(0).sum()), **evaluate(book, params)))
    return pd.DataFrame(results), weekly


def parameters(average):
    params = load_parameters(*PARAMETER_FILES)
    p = params["treatment_cost_nok_per_kg_treated.thermal"]
    params[p.name] = Parameter(p.name, average["cost_nok_per_kg"], p.unit, "national average (run_breakeven.py)", "data")
    return params


def sweep(job):
    """All burdens for one cycle."""
    row, average = job
    row = pd.Series(row)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    cfg = replace(cfg, delta_tgc_thermal=average["delta_tgc"], mortality_daily_thermal=average["mortality_daily"],
                  partial_site_coverage=average["coverage"])
    inputs, params, po = (cfg, strategies, site, profile, cycle_id), parameters(average), int(row.production_area_code)
    base, weekly = simulate(inputs, [], params, po)
    window = weekly.loc[weekly.scenario_id.eq("conventional_matched"), "date"]
    density = weekly_density(profile, pd.DatetimeIndex(window)).sort_values(ascending=False, kind="stable")
    out = []
    for n in BURDENS:
        k = round(n * len(window) / 52)
        result = base if n == 0 else simulate(inputs, list(density.index[:k]), params, po)[0]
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
    """Cost per kg against treatment weeks per year for one cycle; break-even where the lines cross."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scenarios.figures import STYLE, STRATEGIES, WIDTH, MUTED
    g = data[data.key.eq(key)]
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 3.4))
        for sid, (label, color, _) in STRATEGIES.items():
            s = g[g.scenario_id.eq(sid)].sort_values("burden")
            ax.plot(s.burden, s.lcop_nok_per_kg_gutted, color=color, lw=2, label=label)
        ax.set_xlim(0, 30)
        ax.set_xlabel("Treatment weeks per year")
        ax.set_ylabel("Production cost (NOK per kg gutted)")
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.2), ncol=4, frameon=False)
        fig.tight_layout()
        fig.savefig(path, dpi=200)
        fig.savefig(path.with_suffix(".pdf"))
        plt.close(fig)


def main(workers=18):
    OUT.mkdir(parents=True, exist_ok=True)
    average = national_treatment(ModelConfig(), load_parameters(*PARAMETER_FILES))
    pd.Series(average).to_csv(OUT / "average_treatment.csv", header=["value"])
    print(pd.Series(average).round(4).to_string())
    excluded = set(pd.read_csv(ROOT / "outputs/all_cycles/excluded.csv").key)
    cycles = [r._asdict() for r in load_cycles().itertuples(index=False) if r.key not in excluded]
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(sweep, [(c, average) for c in cycles]), ignore_index=True)
    ref = data[data.scenario_id.eq("conventional_matched")].set_index(["key", "burden"]).lcop_nok_per_kg_gutted
    data["gap_nok_per_kg"] = data.lcop_nok_per_kg_gutted - data.set_index(["key", "burden"]).index.map(ref)
    data.to_csv(OUT / "breakeven_runs.csv", index=False)
    table = []
    for (key, sid), g in data[data.scenario_id.ne("conventional_matched")].groupby(["key", "scenario_id"], sort=False):
        g = g.sort_values("burden").reset_index(drop=True)
        complete = data[data.key.eq(key)].groupby("burden").policy_status.apply(lambda s: s.eq("harvested").all())
        table.append(dict(key=key, locality_id=g.locality_id.iloc[0], production_area_code=g.production_area_code.iloc[0],
                          scenario_id=sid, gap_at_0=g.gap_nok_per_kg.iloc[0],
                          breakeven_weeks_per_year=breakeven(g.burden, g.gap_nok_per_kg),
                          censored_above=int(complete[~complete].index.min()) if (~complete).any() else None))
    table = pd.DataFrame(table)
    table.to_csv(OUT / "breakeven_summary.csv", index=False)
    # Same example cycle as the results figures: median conventional cost with the reported treatments
    history = pd.read_csv(ROOT / "outputs/all_cycles/summary.csv")
    conv = (history[history.scenario_id.eq("conventional_matched") & history.key.isin(data.key)]
            .set_index("key").lcop_nok_per_kg_gutted.sort_values())
    example_figure(data, conv.index[len(conv) // 2], OUT / "breakeven_example.png")
    for sid, g in table.groupby("scenario_id"):
        b = g.breakeven_weeks_per_year
        print(f"{sid:20s} cycles {len(g)}  break-even found {b.notna().sum()}  median {b.median():.1f}  "
              f"p10 {b.quantile(.1):.1f}  p90 {b.quantile(.9):.1f}")


if __name__ == "__main__":
    main()
