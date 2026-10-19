"""Kombo 5, fase 2: one production cycle at one site in many possible futures.

    python run_forward.py                       settings in config/forward.json
    python run_forward.py --futures 7 --out test quick test

Requires fase 1 (python run_weekly_lice_model.py). Each future has the dates of the
site's observed cycle (Naveide cycle 5), a weekly block-bootstrapped environment
(src/forward/environment.py) and lice treatments simulated week by week from the fase 1
model (src/forward/treatments.py). Every rule of the grid is priced in every future with
the unchanged kombo 4 engine, and also on the observed cycle (the historical model,
kombo 4) for comparison.

Writes outputs/forward/<site>_cycle<N>[_<out>]/:
    results.npz        metrics (futures x rules x metrics), weekly cumulative mortality
                       and treatment weeks (futures x rules x weeks)
    meta.json          rules, metric names, dates, per-future information, the historical
                       model's metrics and weekly series
    run_manifest.json  status, settings and input hashes
"""
from datetime import datetime, timezone
from multiprocessing import Pool, cpu_count
from pathlib import Path
import argparse
import hashlib
import json
import sys
import warnings

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "stage1"))
sys.path.insert(1, str(ROOT / "src"))
from forward import engine as E
from optimisation.policy_grid import rules as grid_rules

OUT = ROOT / "outputs/forward"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--futures", type=int)
    parser.add_argument("--out", default="")
    parser.add_argument("--processes", type=int, default=max(1, cpu_count() - 1))
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    fwd = E.load_forward_settings(ROOT)
    n = args.futures or fwd["futures"]
    st = E.setup(ROOT, fwd)
    out = OUT / (f"{st['key']}_cycle{fwd['cycle']}" + (f"_{args.out}" if args.out else ""))
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(status="running", started_utc=datetime.now(timezone.utc).isoformat(), futures=n)
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    hctx = E.historical_context(st)
    rule_list = grid_rules(hctx)
    keys = [f"{s}|{t or 0}|{h:g}" for s, t, h in rule_list]
    weeks = st["weeks"]
    print(f"{st['entry']['name']} cycle {fwd['cycle']}: {weeks} weeks from {st['dates'][0]:%Y-%m-%d}, "
          f"{len(keys)} rules, {n} futures", flush=True)

    with Pool(args.processes, initializer=E.init_worker, initargs=(str(ROOT),)) as pool:
        hist = {k: (m, s) for k, m, s in pool.map(E.history_task, rule_list, chunksize=4)}
        print("  historical model priced", flush=True)
        R, M = len(keys), len(E.METRICS)
        metrics = np.full((n, R, M), np.nan)
        mort = np.full((n, R, weeks), np.nan, dtype=np.float32)
        treat = np.zeros((n, R, weeks), dtype=np.uint8)
        info = [None] * n
        done = 0
        for i, m, s, inf in pool.imap_unordered(E.task, range(n), chunksize=1):
            for j, k in enumerate(keys):
                metrics[i, j] = m[k]
                ms, ts = s[k]["mortality"][:weeks], s[k]["treated"][:weeks]
                mort[i, j, :len(ms)] = ms
                treat[i, j, :len(ts)] = ts
            info[i] = inf
            done += 1
            if done % 7 == 0 or done == n:
                print(f"  {done}/{n} futures priced", flush=True)

    np.savez_compressed(out / "results.npz", metrics=metrics, mortality=mort, treated=treat)
    tm = st["treatments"]
    meta = dict(
        site=st["key"], name=st["entry"]["name"], locality_id=st["entry"]["locality_id"], cycle=fwd["cycle"],
        stocked=st["dates"][0].strftime("%Y-%m-%d"), weeks=weeks, dates=[d.strftime("%Y-%m-%d") for d in st["dates"]],
        futures=n, seed=fwd["seed"], prices=fwd["prices_nok_per_kg_gutted"], reference_rule=fwd["reference_rule"],
        harvest_weights_kg=fwd["harvest_weights_kg"], transfer_weights_g=fwd["transfer_weights_g"],
        initial_fish=st["cfg"].initial_fish, initial_weight_g=st["cfg"].initial_weight_g,
        rules=[dict(key=k, strategy=s, transfer_g=t, harvest_kg=h) for k, (s, t, h) in zip(keys, rule_list)],
        metrics=E.METRICS, future_info=info,
        historical=dict(metrics={k: hist[k][0] for k in keys}, series={k: hist[k][1] for k in keys},
                        observed_treatment_weeks=[d.strftime("%Y-%m-%d") for d in
                                                  st["export"].loc[st["export"].date.between(st["dates"][0], st["dates"][-1])
                                                                   & st["export"].intervention_count.gt(0), "date"]]),
        treatment_model=dict(theta_mean=tm.theta_shape / tm.theta_rate, theta_shape=tm.theta_shape, theta_rate=tm.theta_rate,
                             cycle_shape=tm.cycle_shape, year_effect=tm.year_effect, lag=tm.lag, site_terms=tm.site_terms,
                             spring_weeks=[w for w, v in tm.spring.items() if v], records=len(tm.records)),
        settings=fwd)
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":"), default=float), encoding="utf-8")
    inputs = [ROOT / "config/forward.json", ROOT / "config/optimisation.json", ROOT / "outputs/weekly_lice/model.json",
              ROOT / st["entry"]["lusedata"], ROOT / st["entry"]["preventlice"], *sorted((ROOT / "src").rglob("*.py")),
              Path(__file__)]
    manifest.update(status="complete", finished_utc=datetime.now(timezone.utc).isoformat(), rules=len(keys),
                    input_sha256={str(p.relative_to(ROOT)): sha256(p) for p in inputs})
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
