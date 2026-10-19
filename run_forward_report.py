"""Kombo 5 reports from run_forward.py (no simulation here):

    python run_forward_report.py            outputs/forward/<site>_cycle<N>
    python run_forward_report.py --out test outputs/forward/<site>_cycle<N>_test

Writes outputs/economics/
    forward_economic_report.html    the simulated cycle at 70, 80, 90 and 100 NOK/kg:
                                    recommended rule per strategy, heatmaps (two-phase
                                    strategies), EAV by harvest weight (one technology),
                                    costs, lice treatments and mortality
    forward_comparison_report.html  the simulated cycle against the historical model
                                    (kombo 4, the observed cycle)
"""
from datetime import datetime
from pathlib import Path
import argparse
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.parameters import load_parameters, value
from forward import summary as SM
from optimisation.policy_grid import PARAMETER_FILES

ECON = ROOT / "outputs/economics"


def load(out):
    with open(ROOT / "config/forward.json", encoding="utf-8") as f:
        fwd = json.load(f)
    folder = ROOT / "outputs/forward" / (f"{fwd['site']}_cycle{fwd['cycle']}" + (f"_{out}" if out else ""))
    manifest = json.loads((folder / "run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("status") != "complete":
        sys.exit(f"{folder}: run not complete; run run_forward.py first")
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    arrays = np.load(folder / "results.npz")
    r = value(load_parameters(*(ROOT / p for p in PARAMETER_FILES)), "discount_rate_real_annual")
    return SM.Futures(meta, arrays, r), meta


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 5)
    if isinstance(x, np.integer):
        return int(x)
    return x


def common(F, meta):
    tmi = meta["treatment_model"]
    sched = np.array([fi["treatment_weeks"] for fi in meta["future_info"]])
    temps = np.array([fi["temperature"] for fi in meta["future_info"]])
    return dict(name=meta["name"], locality_id=meta["locality_id"], cycle=meta["cycle"], stocked=meta["stocked"],
                weeks=meta["weeks"], dates=meta["dates"], futures=F.n, prices=meta["prices"], r=F.r,
                initial_fish=meta["initial_fish"], initial_weight_g=meta["initial_weight_g"],
                labels=SM.LABELS, cost_labels=SM.COST_LABELS, strategies=SM.STRATEGIES,
                harvest_weights=meta["harvest_weights_kg"], transfer_weights=meta["transfer_weights_g"],
                rules=len(F.keys), eligible=int(F.eligible.sum()),
                treatment_model=tmi, schedule_weeks=SM.stats(sched),
                schedule_hist=np.histogram(sched, bins=range(0, 42, 2))[0].tolist(),
                temperature=dict(p10=np.percentile(temps, 10, axis=0).round(2).tolist(),
                                 p50=np.percentile(temps, 50, axis=0).round(2).tolist(),
                                 p90=np.percentile(temps, 90, axis=0).round(2).tolist()),
                generated=datetime.now().strftime("%d.%m.%Y %H:%M"))


def comparison_page(F, price):
    page = SM.price_page(F, price)
    hist_top = F.hist_best(price)
    rows = []
    for sid in SM.STRATEGIES:
        hk = F.hist_best(price, sid)
        if hk is None:
            continue
        j = F.keys.index(hk)
        ex = next((s for s in page["strategies"] if s["strategy"] == sid and not s.get("missing")), None)
        rows.append(dict(strategy=sid, label=SM.LABELS[sid], key=hk, rule=F.rule[hk], top=hk == hist_top,
                         eligible=bool(F.eligible[j]),
                         historical=SM.hist_summary(F, hk, price), simulated=SM.rule_summary(F, j, price),
                         eav_futures=[round(float(v), 3) for v in F.eav(price)[:, j]],
                         weekly=SM.weekly(F, j), hist_series=F.meta["historical"]["series"][hk],
                         ex_ante=dict(key=ex["key"], rule=ex["rule"], eav=ex["summary"]["eav"]["mean"],
                                      hist_eav=F.hist_eav(price, ex["key"])) if ex else None))
    return dict(price=price, hist_top=hist_top, rows=rows, sim_top=page["top"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    F, meta = load(args.out)
    base = common(F, meta)
    ECON.mkdir(parents=True, exist_ok=True)
    for name, pages in (("forward_economic", [SM.price_page(F, p) for p in meta["prices"]]),
                        ("forward_comparison", [comparison_page(F, p) for p in meta["prices"]])):
        data = clean(dict(base, pages=pages,
                          observed_treatment_weeks=meta["historical"]["observed_treatment_weeks"] if name == "forward_comparison" else None))
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        template = (ROOT / f"src/economics/{name}_template.html").read_text(encoding="utf-8")
        path = ECON / f"{name}_report.html"
        path.write_text(template.replace("/*__DATA__*/null", payload), encoding="utf-8")
        print(f"Report: {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
