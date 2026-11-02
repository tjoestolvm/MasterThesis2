"""Partiell budsjetteringsmodell: every strategy against open net pens over real lice cycles.

    python run_partial_budget_model.py                       every run in config/partial_budget_model.json
    python run_partial_budget_model.py --site naveide --cycle 5
    python run_partial_budget_model.py --budget-only         re-price the cached simulations (seconds)

For one case site and cycle:
  1. borrowed cycles: real open-net cycles from the same production area (lusekoordinering.no,
     stocked from 2018, stocking within ±8 weeks of the case's, so the season matches);
  2. every strategy is simulated at the case site with each borrowed cycle's treatments (and
     with the case's own observed treatments), with one fixed harvest rule; the alternatives
     are simulated again under each assumption variant (exponent of the submerged rule, share
     of treatments kept and mortality in the semi-closed unit). The simulations are cached in
     outputs/partial_budget_model/<site>/cycle_<N>/outcomes.pkl;
  3. partial budget against open net pens for every borrowed cycle: dLCOP split into cost
     categories, the break-even investment in a semi-closed unit and in the submergence
     equipment, and dEAV at fixed prices as a check, under economic variants (one input at a
     time, licence, cost level, best and worst case);
  4. break-even lice burden: where dLCOP crosses zero against the borrowed cycles' treatment
     weeks per year, and the site temperature and salinity it corresponds to (Chapter 5).
Writes outputs/partial_budget_model/<site>/cycle_<N>/results.json; figures and the page are
built by run_partial_budget_report.py.
"""
import argparse
import json
import pickle
import statistics
import sys
import time
from multiprocessing import Pool, cpu_count
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics import skeleton
from optimisation import policy_grid as pg
from partial_budget_model import budget, engine, library, threshold

OUT = ROOT / "outputs/partial_budget_model"
SETTINGS = ROOT / "config/partial_budget_model.json"


def r3(x):
    return None if x is None else round(float(x), 3)


def break_even_items(sid, items):
    out = {}
    if "semi_closed" in sid:
        out["semi_closed"] = items["semi_closed"]
    if "submerged" in sid:
        out["submerged"] = items["submerged"]
    return out


def scenario_ids(settings):
    """{strategy id: scenario ids it is built from}."""
    out = {}
    for spec in settings["strategies"]:
        if "staged_config" in spec:
            c = json.loads((ROOT / spec["staged_config"]).read_text(encoding="utf-8-sig"))
            out[spec["id"]] = {c["nursery_scenario_id"], c["growout_scenario_id"]}
        else:
            out[spec["id"]] = {spec["scenario"]}
    return out


def rule_key(sid, staged, rule):
    return pg.key(sid, rule["transfer_weight_g"] if staged else None, rule["harvest_weight_kg"])


def simulate(site_key, cycle_id, table, weeks, s, processes):
    """Steps 1-2; returns the cache (also written to outcomes.pkl)."""
    t0 = time.time()
    inp = engine.case_inputs(ROOT, site_key, cycle_id)
    stocked = inp["cycle"].cycle_start
    matches = library.matching(table, inp["production_area"], stocked, s["stocking_window_weeks"])
    if matches.empty:
        print(f"{site_key} {cycle_id}: no borrowed cycles")
        return None
    sids = [spec["id"] for spec in inp["settings"]["strategies"]]
    staged = {spec["id"]: "staged_config" in spec for spec in inp["settings"]["strategies"]}
    keys = {sid: rule_key(sid, staged[sid], s["rule"]) for sid in sids}
    uses = scenario_ids(inp["settings"])

    observed = inp["active"][library.FIELDS].reset_index(drop=True).copy()
    for f in library.FIELDS[1:]:
        observed[f] = observed[f].fillna("").astype(str)
    frames = [("observert", observed)] + [(cid, weeks[cid]) for cid in matches.cycle_id]
    jobs = []
    for name, a in s["assumptions"].items():
        if name.startswith("_"):
            continue
        changed = set(a["overrides"])
        run = sids if name == "base" else [sid for sid in sids if uses[sid] & changed]
        jobs += [(name, cid, frame, [keys[sid] for sid in run], a["overrides"]) for cid, frame in frames]
    outcomes = {}
    with Pool(processes, initializer=engine.init_worker, initargs=(str(ROOT), site_key, cycle_id)) as pool:
        for name, cid, out in pool.imap_unordered(engine.scenario_task, jobs, chunksize=1):
            outcomes.setdefault(name, {}).setdefault(cid, {}).update(out)

    active = inp["active"]
    observed_weeks = int((~active.beyond_observed_fallow.astype(bool)).sum())
    cache = dict(site_key=site_key, cycle_id=cycle_id, entry=inp["entry"], production_area=inp["production_area"],
                 stocked=stocked, active_weeks=observed_weeks,
                 observed_treatment_weeks=int(observed.intervention_count.gt(0)[~active.beyond_observed_fallow.astype(bool)].sum()),
                 matches=matches, strategies=sids, rule=dict(s["rule"]), basis=skeleton.basis(inp["params"]),
                 outcomes=outcomes)
    out = OUT / site_key / f"cycle_{cycle_id}"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "outcomes.pkl", "wb") as fh:
        pickle.dump(cache, fh, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"{inp['entry']['name']} {cycle_id} (PO {inp['production_area']}): {len(matches)} borrowed cycles, "
          f"{len(jobs)} simulation jobs, {(time.time() - t0) / 60:.1f} min")
    return cache


def merged(chosen, variants):
    """One variant from several one-at-a-time variants (no input appears twice)."""
    out = {"multipliers": {}}
    for k in chosen:
        v = variants[k]
        out["multipliers"].update(v.get("multipliers", {}))
        if v.get("rate") is not None:
            out["rate"] = v["rate"]
    return out


def rows_for(cache, outcomes, sid, v, s, eav_prices=()):
    """compare() for every scenario of one strategy under one economic variant."""
    b = budget.basis_for(cache["basis"], v, s["mtb_price_nok_per_tonne"])
    mult = v.get("multipliers") or None
    base_out = cache["outcomes"]["base"]
    items = break_even_items(sid, s["break_even_items"])
    return [budget.compare(outcomes[cid][sid], base_out[cid][s["baseline"]], b, mult, items, eav_prices)
            for cid in cache["ids"]]


def pack(rows):
    return dict(d=[r3(c["d_lcop"]) if c else None for c in rows],
                be_semi=[r3(c["break_even"].get("semi_closed")) if c else None for c in rows],
                be_sub=[r3(c["break_even"].get("submerged")) if c else None for c in rows])


def median_d(rows):
    vals = [c["d_lcop"] for c in rows[1:] if c]          # borrowed cycles only
    return statistics.median(vals) if vals else float("inf")


def thresholds(packed, burden, s):
    """Break-even burden and the temperature and salinity it corresponds to."""
    t = threshold.break_even(burden[1:], packed["d"][1:], s["bootstrap_draws"], seed=20261027)
    if t is None:
        return None
    m = s["burden_model"]
    for name in m["characteristics"]:
        t[name] = {k: r3(threshold.characteristic(t[src], m, name)) for k, src in
                   (("value", "burden"), ("lo", "lo"), ("hi", "hi"))}
    return {k: (r3(x) if isinstance(x, float) else x) for k, x in t.items()}


def price_budget(cache, s):
    """Steps 3-4; writes results.json."""
    cache["ids"] = ["observert"] + list(cache["matches"].cycle_id)
    variants = {k: v for k, v in s["variants"].items() if not k.startswith("_")}
    assumptions = {k: v for k, v in s["assumptions"].items() if not k.startswith("_")}
    strategies = [sid for sid in cache["strategies"] if sid != s["baseline"]]
    base_out = cache["outcomes"]["base"]
    matches = cache["matches"]
    burden = [52 * cache["observed_treatment_weeks"] / cache["active_weeks"]] + \
             [52 * row.treatment_weeks / row.weeks for row in matches.itertuples()]
    groups = {}
    for k, v in variants.items():
        if v.get("group"):
            groups.setdefault(v["group"], []).append(k)

    econ, single, items_base, eav, choices = {}, {}, {}, {}, {}
    for vname, v in variants.items():
        if v.get("combine"):
            continue
        econ[vname] = {}
        for sid in strategies:
            rows = rows_for(cache, base_out, sid, v, s, s["eav_prices_nok_per_kg_gutted"] if vname == "base" else ())
            econ[vname][sid] = pack(rows)
            single[(vname, sid)] = median_d(rows)
            if vname == "base":
                items_base[sid] = [{k: r3(x) for k, x in c["items"].items()} if c else None for c in rows]
                eav[sid] = {str(p): [r3(c["d_eav"][str(p)]) if c else None for c in rows]
                            for p in s["eav_prices_nok_per_kg_gutted"]}
    # Best and worst case per strategy: each grouped input on the side with the lowest
    # (highest) median dLCOP against open, base value included.
    for combo, v in variants.items():
        if not v.get("combine"):
            continue
        econ[combo], choices[combo] = {}, {}
        pick = min if v["combine"] == "best" else max
        for sid in strategies:
            chosen = [pick(["base"] + ks, key=lambda k: single[(k, sid)]) for ks in groups.values()]
            chosen = [k for k in chosen if k != "base"]
            choices[combo][sid] = chosen
            econ[combo][sid] = pack(rows_for(cache, base_out, sid, merged(chosen, variants), s))

    assumed = {"base": econ["base"]}
    for name in assumptions:
        if name == "base" or name not in cache["outcomes"]:
            continue
        outs = cache["outcomes"][name]
        assumed[name] = {sid: pack(rows_for(cache, outs, sid, variants["base"], s))
                         for sid in strategies if sid in next(iter(outs.values()))}

    thr = dict(economic={v: {sid: thresholds(econ[v][sid], burden, s) for sid in econ[v]} for v in econ},
               assumptions={a: {sid: thresholds(assumed[a][sid], burden, s) for sid in assumed[a]} for a in assumed})

    bio = {}
    for sid in cache["strategies"]:
        bio[sid] = [{f: base_out[cid][sid].get(f) for f in ("production_weeks", "treatment_weeks", "survival", "treatment_deaths", "gutted_t", "fallback")}
                    if base_out[cid][sid].get("admissible") else None for cid in cache["ids"]]
    open_lcop = [budget.lcop(base_out[cid][s["baseline"]]["skel"],
                             budget.basis_for(cache["basis"], {}, s["mtb_price_nok_per_tonne"]), None)[0]
                 if base_out[cid][s["baseline"]].get("admissible") else None for cid in cache["ids"]]
    entry = cache["entry"]
    scen = [dict(id="observert", site=entry["locality_id"], name=f"{entry['name']} (observert)",
                 stocked=str(cache["stocked"].date()), weeks=cache["active_weeks"],
                 treatment_weeks=cache["observed_treatment_weeks"], burden=r3(burden[0]))]
    scen += [dict(id=row.cycle_id, site=int(row.site), name=row.site_name, stocked=str(row.stocked.date()),
                  weeks=int(row.weeks), treatment_weeks=int(row.treatment_weeks), burden=r3(b))
             for row, b in zip(matches.itertuples(), burden[1:])]
    items = cache["basis"]["items"]
    result = dict(
        site=cache["site_key"], name=entry["name"], locality_id=entry["locality_id"], cycle=cache["cycle_id"],
        stocked=str(cache["stocked"].date()), production_area=cache["production_area"], baseline=s["baseline"],
        rule=cache["rule"], strategies=strategies, lcop_open=[r3(x) for x in open_lcop],
        variants={k: dict(label=v["label"], group=v.get("group"), kind=v.get("kind", "single" if v.get("group") else "scenario"))
                  for k, v in variants.items()},
        assumptions={k: a["label"] for k, a in assumptions.items()},
        groups={g: s["groups"][g] for g in groups}, choices=choices,
        investment=dict(semi_closed=items[s["break_even_items"]["semi_closed"]]["investment"] / 1e6,
                        submerged=items[s["break_even_items"]["submerged"]]["investment"] / 1e6),
        settings=dict(stocking_window_weeks=s["stocking_window_weeks"], first_stocking_year=s["first_stocking_year"],
                      cycle_weeks=s["cycle_weeks"], mtb_price=s["mtb_price_nok_per_tonne"],
                      eav_prices=s["eav_prices_nok_per_kg_gutted"]),
        scenarios=scen, econ=econ, assumed=assumed, eav=eav, items=items_base, bio=bio, thresholds=thr)
    out = OUT / cache["site_key"] / f"cycle_{cache['cycle_id']}"
    (out / "results.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{entry['name']} {cache['cycle_id']}: {len(matches)} borrowed cycles, "
          f"open LCOP median {statistics.median([x for x in open_lcop[1:] if x]):.1f} NOK/kg")
    for sid in strategies:
        d = [x for x in econ["base"][sid]["d"][1:] if x is not None]
        t = thr["economic"]["base"][sid]
        tb = "–" if not t or t["burden"] is None else f"{t['burden']:.1f} ({t['lo'] or float('nan'):.1f}–{t['hi'] or float('nan'):.1f})"
        print(f"  {sid:28s} dLCOP median {statistics.median(d):6.2f} NOK/kg, cheaper in {sum(x < 0 for x in d) / len(d):4.0%}, "
              f"break-even burden {tb} treatment weeks/yr")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site")
    parser.add_argument("--cycle", type=int)
    parser.add_argument("--budget-only", action="store_true", help="re-price outcomes.pkl without simulating")
    parser.add_argument("--processes", type=int, default=max(1, cpu_count() - 1))
    args = parser.parse_args()
    s = json.loads(SETTINGS.read_text(encoding="utf-8"))
    runs = [(args.site, args.cycle)] if args.site else [tuple(x) for x in s["runs"]]
    if not args.budget_only:
        table, weeks = library.build(ROOT, s)
        print(f"Library: {len(table)} complete cycles stocked from {s['first_stocking_year']}")
    for site_key, cycle_id in runs:
        if args.budget_only:
            with open(OUT / site_key / f"cycle_{cycle_id}" / "outcomes.pkl", "rb") as fh:
                cache = pickle.load(fh)
        else:
            cache = simulate(site_key, cycle_id, table, weeks, s, args.processes)
        if cache:
            price_budget(cache, s)


if __name__ == "__main__":
    main()
