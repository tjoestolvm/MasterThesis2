"""Break-even treatment burden: synthetic treatment schedules instead of the site's history.

For each case-site cycle, the reported treatments are replaced by N treatment weeks per
year (N = 0, 2, ..., 30) of the conventional cycle. The weeks are placed where the modelled
copepodid density at 1-15 m (PreventLice) is highest. Each week holds one average Norwegian
treatment: national method mix and scope (BarentsWatch 2024-25) with the Walde et al. (2023)
growth loss, mortality and cost, coverage-weighted. Everything else (temperature, growth,
stocking) is site-specific, and the removal rules are those of the historical runs.
The break-even burden N* is where a strategy's LCOP equals the conventional LCOP.

Model code is not changed: the average treatment is entered as the thermal method with its
parameters replaced, in memory only.
"""
from dataclasses import replace
from pathlib import Path
import json
import math
import sys
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data
from aquaculture_model.validation import detect_cycles
from production_strategies.base import StrategyConfig
from production_strategies.staged import load_staged_strategy
from production_strategies.submerged import INTERVENTION_FIELDS
from scenarios import runner
from scenarios.economic_input import economic_input
from economics.parameters import load_parameters, value, Parameter
from economics.cashflows import ledger, evaluate
from run_economic_comparison import PARAMETER_FILES

CYCLES = [("naveide", 4), ("naveide", 5), ("rundreimstranda", 5), ("kaholmen", 4), ("kaholmen", 5),
          ("skarvberget", 3), ("skarvberget", 4)]
BURDENS = range(0, 31, 2)
TREATMENTS = [ROOT / f"stage1/data/raw/barentswatch_treatments_{y}.csv" for y in (2024, 2025)]
OUT = ROOT / "outputs/breakeven"
METHOD, NOTE = "termisk behandling", "deler av lokaliteten"  # carrier of the average treatment


def national_treatment(cfg, params):
    """Coverage and coverage-weighted effects of the average reported treatment, 2024-25."""
    d = pd.concat(pd.read_csv(p, encoding="utf-8-sig") for p in TREATMENTS)
    kind = d["Type behandling"].map({"termisk behandling": "thermal", "mekanisk behandling": "mechanical",
                                     "ferskvannsbehandling": "freshwater", "badebehandling": "bath"})
    bath = kind.eq("bath")
    kind[bath] = np.where(d.loc[bath, "Virkestoff"].eq("Hydrogenperoksid"), "hydrogen_peroxide", "medicinal")
    d = d.assign(category=kind).dropna(subset=["category"])  # in-feed and 'other' have no effect estimate
    q = np.where(d.Omfang.eq("hele lokaliteten"), 1.0, cfg.partial_site_coverage)
    c = d.category
    tgc = c.map(lambda k: getattr(cfg, f"delta_tgc_{k}"))
    p = c.map(lambda k: -math.expm1(-cfg.treatment_mortality_days * getattr(cfg, f"mortality_daily_{k}")))
    cost = c.map(lambda k: value(params, f"treatment_cost_nok_per_kg_treated.{k}"))
    mix = c.value_counts(normalize=True)
    w = q / q.sum()
    p_bar = float((w * p).sum())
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
    chosen = out.date.isin(weeks)
    out.loc[chosen, ["intervention_count", "intervention_methods", "intervention_notes"]] = [1, METHOD, NOTE]
    return out


def run(site_key, cycle_id, weeks, cfg, strategies, profile, params):
    """LCOP and its items per strategy for one schedule; also the weekly biology."""
    entry = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))[site_key]
    site = load_site_data(ROOT / entry["lusedata"], entry["locality_id"])
    cycle = detect_cycles(site).set_index("cycle_id").loc[cycle_id]
    cycle = pd.Series(cycle, name=cycle_id)
    data = with_schedule(site, cycle, weeks)
    # Scheduled weeks may fall after the observed fallowing, where the runner blanks records.
    original = runner.extension_weeks
    def extension(site_, profile_, cycle_, max_weeks):
        ext = original(site_, profile_, cycle_, max_weeks)
        hit = ext.date.isin(weeks)
        ext.loc[hit, ["intervention_count", "intervention_methods", "intervention_notes"]] = [1, METHOD, NOTE]
        return ext
    runner.extension_weeks = extension
    try:
        summary, weekly, _, _ = runner.compare(data, profile, cfg, strategies, operational=True,
                                               cycle_id=cycle_id, max_extension_weeks=52)
    finally:
        runner.extension_weeks = original
    rows = economic_input(weekly, summary, strategies, cfg)
    results = []
    for s in strategies:
        if s.technology == "staged":
            c = s.stage_configs(cfg)
            plant = [(s.nursery.technology, c["nursery"].cages), (s.growout.technology, c["growout"].cages)]
        else:
            plant = [(s.technology, s.model_config(cfg).cages)]
        g = rows.loc[rows.scenario_id.eq(s.scenario_id)]
        book = ledger(g, plant, params, value(params, f"sites.{site_key}.fallow_weeks"),
                      value(params, f"sites.{site_key}.red_area_capacity_cut_share"))
        status = summary.set_index("scenario_id").at[s.scenario_id, "policy_status"]
        treated = int(g.treatment_count.gt(0).sum())
        results.append(dict(scenario_id=s.scenario_id, policy_status=status, treatment_weeks=treated,
                            **evaluate(book, params)))
    return pd.DataFrame(results), weekly


def setup(site_key, average):
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    entry = sites[site_key]
    cfg = replace(ModelConfig(), locality_id=entry["locality_id"],
                  **json.loads((ROOT / entry["setup"]).read_text(encoding="utf-8")), harvest_policy="whole_cohort")
    cfg = replace(cfg, delta_tgc_thermal=average["delta_tgc"], mortality_daily_thermal=average["mortality_daily"],
                  partial_site_coverage=average["coverage"])
    strategies = [StrategyConfig(**r) for r in json.loads((ROOT / "config/scenarios/naveide.json").read_text(encoding="utf-8"))]
    strategies.append(load_staged_strategy(ROOT / "config/scenarios/semi_closed_to_open.json", strategies))
    profile = pd.read_csv(ROOT / entry["preventlice"], parse_dates=["date"])
    return cfg, strategies, profile


def breakeven(burden, gap):
    """Smallest burden where the gap to conventional reaches zero (linear interpolation)."""
    if gap.iloc[0] <= 0:
        return 0.0
    for i in range(1, len(gap)):
        if gap.iloc[i] <= 0:
            x0, x1, y0, y1 = burden.iloc[i - 1], burden.iloc[i], gap.iloc[i - 1], gap.iloc[i]
            return float(x0 + (x1 - x0) * y0 / (y0 - y1))
    return float("nan")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    params = load_parameters(*PARAMETER_FILES)
    average = national_treatment(ModelConfig(), params)
    p = params["treatment_cost_nok_per_kg_treated.thermal"]
    params["treatment_cost_nok_per_kg_treated.thermal"] = Parameter(p.name, average["cost_nok_per_kg"], p.unit,
                                                                    "national average (run_breakeven.py)", "data")
    pd.Series(average).to_csv(OUT / "average_treatment.csv", header=["value"])
    print(pd.Series(average).to_string())
    rows = []
    for site_key, cycle_id in CYCLES:
        cfg, strategies, profile = setup(site_key, average)
        base, weekly = run(site_key, cycle_id, [], cfg, strategies, profile, params)
        window = weekly.loc[weekly.scenario_id.eq("conventional_matched"), "date"]
        density = weekly_density(profile, pd.DatetimeIndex(window)).sort_values(ascending=False, kind="stable")
        for n in BURDENS:
            k = round(n * len(window) / 52)
            weeks = list(density.index[:k])
            result = base if n == 0 else run(site_key, cycle_id, weeks, cfg, strategies, profile, params)[0]
            rows.append(result.assign(site=site_key, cycle=cycle_id, burden=n, scheduled_weeks=k,
                                      window_weeks=len(window)))
            print(site_key, cycle_id, n, k, result.set_index("scenario_id").lcop_nok_per_kg_gutted.round(2).to_dict())
    data = pd.concat(rows, ignore_index=True)
    data.to_csv(OUT / "breakeven_runs.csv", index=False)
    ref = data.loc[data.scenario_id.eq("conventional_matched")].set_index(["site", "cycle", "burden"]).lcop_nok_per_kg_gutted
    data["gap_nok_per_kg"] = data.lcop_nok_per_kg_gutted - data.set_index(["site", "cycle", "burden"]).index.map(ref)
    data.to_csv(OUT / "breakeven_runs.csv", index=False)
    table = []
    for (site_key, cycle_id, sid), g in data.loc[data.scenario_id.ne("conventional_matched")].groupby(
            ["site", "cycle", "scenario_id"], sort=False):
        g = g.sort_values("burden")
        table.append(dict(site=site_key, cycle=cycle_id, scenario_id=sid,
                          gap_at_0=g.gap_nok_per_kg.iloc[0], slope_per_week=np.polyfit(g.burden, g.gap_nok_per_kg, 1)[0],
                          breakeven_weeks_per_year=breakeven(g.burden.reset_index(drop=True), g.gap_nok_per_kg.reset_index(drop=True))))
    table = pd.DataFrame(table)
    table.to_csv(OUT / "breakeven_summary.csv", index=False)
    print(table.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
