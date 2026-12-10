"""Sensitivity of the results to the main assumptions: one alternative value per assumption.

Each case in config/economics/sensitivity.json ("cases") changes one main assumption of the thesis
(Section 6.6), either in the economics (parameter values; biology unchanged) or in the biology
(strategy settings; the affected strategies are simulated again). The low and high level of each price
factor ("factors" with levels) is run as an economic case too ("<factor>_low", "<factor>_high"). For every
complete cycle each case is run twice:
  - on the site's reported treatments (historical replay), giving each strategy's LCOP, and
  - on the synthetic treatment schedules of run_breakeven.py (N = 0, 2, ..., 30 treatment weeks per
    year), giving each alternative's break-even burden against conventional production.
Conventional production is affected by the economic cases only; in a biology case only the strategies
the change concerns are simulated again and the others keep their base result.

Writes results/simulation/runs/assumption_cases.csv (per cycle, case and strategy: LCOP and status)
and assumption_breakeven.csv (per cycle, case and alternative: break-even burden, censored from).
run_results.py turns them into the site-level tables. With --variants only the named variants are simulated
("base": the base biology with the economic cases and price-factor levels; or a biology case id) and the
other cases' rows are kept from the existing files (cases no longer in the sensitivity file are dropped).

    python run_assumption_sensitivity.py [--workers N] [--limit N] [--variants base removal_high ...]
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path
import argparse
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.parameters import load_parameters
from economics.sensitivity import LEVELS, expand_cases, load_spec, case_parameters
from run_all import PARAMETER_FILES, RUNS, _run, complete_cycles, costs, cut_capacity, model_inputs
from run_breakeven import BURDENS, breakeven, synthetic, weekly_density
from run_sensitivity import SENSITIVITY

KEEP = ["lcop_nok_per_kg_round", "pv_cost_nok", "pv_round_kg", "status"]



def _modify(strategy, change):
    """The strategy with one biological change applied to its affected stages, or None if unaffected.

    closed_mortality applies to every closed unit (full cycle and nursery)."""
    def stage(s):
        if "lice_exposure_power" in change and s.technology == "submerged":
            return replace(s, lice_exposure_power=change["lice_exposure_power"])
        if s.technology == "semi_closed" and "closed_mortality" in change:
            return replace(s, baseline_cycle_mortality=change["closed_mortality"])
        return s
    if strategy.technology == "staged":
        new = replace(strategy, nursery=stage(strategy.nursery), growout=stage(strategy.growout))
    else:
        new = stage(strategy)
    return None if new == strategy else new


def variants(spec):
    """{variant: (biology change or None, [(case_id, economic case or None)])}: cases grouped by the
    biology they need, so that the base biology is simulated once for the base, the economic cases and
    the price-factor levels."""
    out = {"base": (None, [("base", None)])}
    for case in expand_cases(spec):
        if "biology" in case:
            out[case["id"]] = (case["biology"], [(case["id"], None)])
        else:
            out["base"][1].append((case["id"], case))
    for f in spec["factors"]:
        out["base"][1].extend([(f"{f['id']}_{level}", {"id": f"{f['id']}_{level}", "label": f["label"],
                                                    "economic": {"factor": f["id"], "level": level}})
                               for level in LEVELS if level in f])
    return out


def _price(rows, strategies, cfg, params, spec, po, economic_cases):
    """{case_id: {scenario_id: costs}} for one set of economic input rows."""
    return {case_id: costs(rows, strategies, cfg, case_parameters(params, spec, case), po)
            for case_id, case in economic_cases}


def cycle(row, only=None):
    """All cases (or the variants in `only`) for one cycle: (historical LCOP frame, break-even frame)."""
    row = pd.Series(row)
    spec = load_spec(SENSITIVITY)
    cfg, strategies, site, profile, cycle_id = model_inputs(row)
    params = load_parameters(*PARAMETER_FILES)
    po = cut_capacity(row, params)  # po: cut capacity (t)
    conventional = next(s for s in strategies if s.scenario_id == "conventional")
    # Synthetic schedules: the weeks of highest larval density at 1-15 m within the base conventional cycle.
    base_summary, base_weekly, _, _ = _run((cfg, strategies, site, profile, cycle_id), params, po, synthetic([]))
    window = base_weekly.loc[base_weekly.scenario_id.eq("conventional"), "date"]
    density = weekly_density(profile, pd.DatetimeIndex(window), conventional.depth_min_m,
                             conventional.depth_max_m).sort_values(ascending=False, kind="stable")
    schedules = [(None, None)] + [(n, synthetic(list(density.index[:round(n * len(window) / 52)]))) for n in BURDENS]
    history, sweep = [], []
    for variant, (change, economic_cases) in variants(spec).items():
        if only is not None and variant not in only:
            continue
        if change and change.get("closed_mortality") == "as_open":  # the shared open and submerged cage mortality
            change = {**change, "closed_mortality": cfg.baseline_cycle_mortality}
        if change and "open_mortality" in change:
            # The shared background mortality (open and submerged cages, and their stages in the staged
            # strategies); closed units keep their own. Every strategy is simulated again.
            vcfg, run = replace(cfg, baseline_cycle_mortality=change["open_mortality"]), strategies
        else:
            vcfg = cfg
            run = strategies if change is None else [m for m in (_modify(s, change) for s in strategies) if m is not None]
        for burden, schedule in schedules:
            if schedule is None:  # historical replay: the site's reported treatments
                summary, weekly, rows, _ = _run((vcfg, run, site, profile, cycle_id), params, po)
            else:
                summary, weekly, rows, _ = _run((vcfg, run, site, profile, cycle_id), params, po, schedule)
            status = summary.set_index("scenario_id").policy_status
            weeks = weekly.assign(t=weekly.treatment_count.gt(0)).groupby("scenario_id").t.sum()
            for case_id, result in _price(rows, run, vcfg, params, spec, po, economic_cases).items():
                for s in run:
                    r = result[s.scenario_id]
                    record = dict(key=row.key, case_id=case_id, scenario_id=s.scenario_id,
                                  policy_status=status[s.scenario_id], treatment_weeks=int(weeks[s.scenario_id]),
                                  production_weeks=r.get("production_weeks"), **{k: r[k] for k in KEEP})
                    (history if burden is None else sweep).append(dict(record, burden=burden) if burden is not None else record)
    return pd.DataFrame(history), breakevens(pd.DataFrame(sweep), spec)


def breakevens(sweep, spec):
    """Break-even burden per case and alternative; in a biology case the conventional runs are the base ones
    of the same run (so --variants always includes the base)."""
    base_conv = sweep[sweep.case_id.eq("base") & sweep.scenario_id.eq("conventional")].set_index("burden")
    out = []
    for case_id, d in sweep.groupby("case_id", sort=False):
        conv = d[d.scenario_id.eq("conventional")].set_index("burden")
        if conv.empty:
            conv = base_conv
        rate = (conv.treatment_weeks / conv.production_weeks * 52)
        for sid, g in d[d.scenario_id.ne("conventional")].groupby("scenario_id", sort=False):
            g = g.set_index("burden").sort_index()
            frame = pd.DataFrame(dict(
                treatment_weeks_per_year=rate.reindex(g.index),
                gap_nok_per_kg=g.lcop_nok_per_kg_round - conv.lcop_nok_per_kg_round.reindex(g.index),
                both_harvested=g.policy_status.eq("harvested") & conv.policy_status.reindex(g.index).eq("harvested")))
            found, censored = breakeven(frame)
            out.append(dict(key=g.key.iloc[0], case_id=case_id, scenario_id=sid,
                            gap_at_0=frame.gap_nok_per_kg.iloc[0],
                            breakeven_weeks_per_year=found, censored_from=censored))
    return pd.DataFrame(out)


def _merge(new, path, valid):
    """New rows plus the existing rows of the valid cases that were not run again."""
    if not path.exists():
        return new
    old = pd.read_csv(path)
    return pd.concat([old[old.case_id.isin(valid - set(new.case_id))], new], ignore_index=True)


def main(workers, limit=None, only=None):
    spec = load_spec(SENSITIVITY)  # fail early on a bad file
    groups = variants(spec)
    if only is not None:
        unknown = set(only) - set(groups)
        if unknown or "base" not in only:
            raise SystemExit(f"--variants must include 'base' (break-even of a biology case uses the base "
                             f"conventional runs) and name known variants; unknown: {sorted(unknown)}")
    cycles = complete_cycles()[:limit] if limit else complete_cycles()
    history, sweep = [], []
    with ProcessPoolExecutor(workers) as pool:
        for i, (h, b) in enumerate(pool.map(partial(cycle, only=only), cycles, chunksize=2), 1):
            history.append(h)
            sweep.append(b)
            if i % 50 == 0 or i == len(cycles):
                print(f"{i}/{len(cycles)}", flush=True)
    history = pd.concat(history, ignore_index=True)
    sweep = pd.concat(sweep, ignore_index=True)
    if only is not None:
        valid = {case_id for _, cases in groups.values() for case_id, _ in cases}
        history = _merge(history, RUNS / "assumption_cases.csv", valid)
        sweep = _merge(sweep, RUNS / "assumption_breakeven.csv", valid)
    history.to_csv(RUNS / "assumption_cases.csv", index=False)
    sweep.to_csv(RUNS / "assumption_breakeven.csv", index=False)
    wide = history.pivot_table(index=["key", "case_id"], columns="scenario_id", values="lcop_nok_per_kg_round")
    base = wide.xs("base", level="case_id")
    print(f"Cycles: {len(cycles)}")
    for case_id in history.case_id.unique():
        w = wide.xs(case_id, level="case_id").combine_first(base)
        gap = w.drop(columns="conventional").sub(w.conventional, axis=0)
        be = sweep[sweep.case_id.eq(case_id) & sweep.censored_from.isna()].groupby("scenario_id").breakeven_weeks_per_year
        print(f"{case_id:28s} cheaper: " + "  ".join(f"{c} {100 * (gap[c] < 0).mean():.0f}%" for c in gap.columns)
              + " | break-even: " + "  ".join(f"{c} {v:.1f}" for c, v in be.median().items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Main-assumption sensitivity: historical replay and break-even per case.")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int, help="run only the first N cycles (testing)")
    parser.add_argument("--variants", nargs="+", help="simulate only these variants (with 'base') and keep the other "
                        "cases' rows from the existing files")
    args = parser.parse_args()
    main(args.workers, args.limit, args.variants)
