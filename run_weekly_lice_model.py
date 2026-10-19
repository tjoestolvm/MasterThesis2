"""Fase 1 (kombo 5): weekly regression of lice-treatment weeks on site and week
characteristics, used to simulate treatments forward in fase 2.

    python run_weekly_lice_model.py

1. Panel (src/weekly/panel.py): weeks with fish at the stage 1 sample site-years,
   2021-2025, in production cycles with an observed stocking.
2. Temperature lag and model chosen by cross-validation with sites held out
   (5 folds of sites; out-of-sample log-loss).
3. Final model (src/weekly/hazard.py): cloglog discrete-time hazard, standard errors
   clustered on 0.5 x 1 degree cells as in chapter 5.
4. Site and cycle levels (empirical Bayes gamma multipliers).
5. Validation of the simulation: every cycle at held-out sites is simulated 300 times
   with the model estimated without its site, and compared with what happened.

Writes outputs/weekly_lice/ (model.json, coefficients.csv, model_selection.csv) and
outputs/economics/weekly_lice_report.html.
"""
from datetime import datetime
from pathlib import Path
import json
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "stage1"))
sys.path.insert(1, str(ROOT / "src"))
from weekly import hazard as H
from weekly import panel as P

OUT = ROOT / "outputs/weekly_lice"
TEMPLATE = ROOT / "src/economics/weekly_lice_template.html"
REPORT = ROOT / "outputs/economics/weekly_lice_report.html"
LAGS = (1, 2, 4, 6, 8)
FOLDS, SEED, SIM_DRAWS = 5, 20261019, 300
MONTHS = ["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"]


def r(x, d=4):
    return None if x is None or not np.isfinite(x) else round(float(x), d)


def label(term):
    names = {"sesong_sin": "Sesong (sinus)", "sesong_cos": "Sesong (cosinus)", "vårgrense": "Vårperiode (lusegrense 0,2)",
             "temperatur": "Sjøtemperatur, snitt siste uker (per °C)", "sal": "Saltholdighet (steg 1, per enhet)",
             "curr_log2": "Strømfart (steg 1, per dobling)", "kernel_active": "Nabotetthet (steg 1, per gårdsekvivalent)"}
    if term in names:
        return names[term]
    if term.startswith("uker_siden_utsett["):
        return f"Uker siden utsett: {term.split('[')[1][:-1]}"
    if term.startswith("uker_siden_behandling["):
        return f"Uker siden forrige behandling: {term.split('[')[1][:-1]}"
    return term


def validate(p, X, y, folds, a, b, rng):
    """Simulate every cycle (>= 26 weeks) at held-out sites; compare with what happened."""
    rows, mo, ms, go, gs, cwo, cws = [], np.zeros(12), np.zeros(12), [], [], {}, {}
    for f in np.unique(folds):
        tr = folds != f
        res = H.fit(y[tr], X[tr])
        test = p.loc[~tr]
        for key, g in test.groupby("cycle_key"):
            if len(g) < 26:
                continue
            base, eff = H.split_eta(res.params, X.loc[g.index])
            m = rng.gamma(a, 1 / a, SIM_DRAWS) * rng.gamma(b, 1 / b, SIM_DRAWS)
            sim = H.simulate(base, eff, m, rng)
            obs = g.treated.to_numpy()
            tot = sim.sum(1)
            rows.append(dict(cycle=key, weeks=len(g), observed=int(obs.sum()), simulated_mean=float(tot.mean()),
                             p10=float(np.percentile(tot, 10)), p90=float(np.percentile(tot, 90)),
                             pit=float((tot < obs.sum()).mean() + 0.5 * (tot == obs.sum()).mean())))
            month = g.date.dt.month.to_numpy() - 1
            np.add.at(mo, month, obs)
            np.add.at(ms, month, sim.mean(0))
            go += list(np.diff(np.flatnonzero(obs)))
            gs += list(np.diff(np.flatnonzero(sim[0])))
            for k, (o, s) in enumerate(zip(obs, sim.mean(0))):
                block = min(k // 4, 25)
                cwo.setdefault(block, []).append(o)
                cws.setdefault(block, []).append(s)
    v = pd.DataFrame(rows)
    bins = [1, 2, 3, 5, 9, 17, 10 ** 6]
    sample = v.sample(min(400, len(v)), random_state=1)
    return dict(
        cycles=len(v), observed_mean=r(v.observed.mean(), 2), simulated_mean=r(v.simulated_mean.mean(), 2),
        observed_sd=r(v.observed.std(), 2), simulated_sd=r(float(np.sqrt((v.simulated_mean.var() + ((v.p90 - v.p10) / 2.563) ** 2).mean())), 2),
        coverage_10_90=r(((v.pit > 0.1) & (v.pit < 0.9)).mean(), 3),
        pit_hist=np.histogram(v.pit, bins=10, range=(0, 1))[0].tolist(),
        month=dict(observed=(mo / mo.sum()).round(4).tolist(), simulated=(ms / ms.sum()).round(4).tolist()),
        gap_bins=["1", "2", "3–4", "5–8", "9–16", "17+"],
        gaps=dict(observed=(np.histogram(go, bins=bins)[0] / len(go)).round(4).tolist(),
                  simulated=(np.histogram(gs, bins=bins)[0] / len(gs)).round(4).tolist()),
        # 4-week blocks since stocking with at least 500 cycle-weeks (late blocks rest on few cycles).
        cycle_week=dict(observed=[r(np.mean(cwo[k]), 4) for k in sorted(cwo) if len(cwo[k]) >= 500],
                        simulated=[r(np.mean(cws[k]), 4) for k in sorted(cws) if len(cws[k]) >= 500]),
        scatter=[[int(o), r(s, 2)] for o, s in zip(sample.observed, sample.simulated_mean)])


def main():
    warnings.filterwarnings("ignore")
    OUT.mkdir(parents=True, exist_ok=True)
    panel, flow = P.build_panel(ROOT, LAGS, with_flow=True)
    keep = panel[[f"temp_lag{k}" for k in LAGS] + H.SITE_TERMS].notna().all(axis=1)
    p = panel.loc[keep].reset_index(drop=True)
    flow.append(dict(step="Med temperatur (alle etterslep) og steg 1-variabler", weeks=len(p), sites=int(p.site.nunique()),
                     cycles=int(p.cycle_key.nunique())))
    years, areas = sorted(p.iso_year.unique()), sorted(p.production_area_id.unique())
    y = p.treated.to_numpy(float)
    folds = H.site_folds(p.site.to_numpy(), FOLDS, SEED)
    null = H.logloss(y, np.full(len(y), y.mean()))

    lag_rows = []
    for k in LAGS:
        ll = H.logloss(y, H.cross_validate(p, ["season", "spring", "temp"], k, years, areas, folds))
        lag_rows.append(dict(lag=k, logloss=r(ll, 6)))
    lag = min(lag_rows, key=lambda x: x["logloss"])["lag"]
    sel = []
    for name, blocks in H.SPECS:
        ll = H.logloss(y, H.cross_validate(p, blocks, lag, years, areas, folds))
        sel.append(dict(model=name, blocks=blocks, logloss=r(ll, 6), r2_out_of_sample=r(1 - ll / null, 4)))
    print(f"temperature lag {lag} weeks; " + "; ".join(f"{s['model']}: {s['r2_out_of_sample']:.3f}" for s in sel))

    blocks = H.SPECS[-1][1]
    X = H.design(p, blocks, lag, years, areas)
    res = H.fit(y, X, groups=p.cell.astype("category").cat.codes)
    expected = H.predict(res, X)
    sites, a, cycles, b = H.site_and_cycle_effects(p, expected)
    coef = pd.DataFrame(dict(term=res.params.index, estimate=res.params.to_numpy(), se=res.bse.to_numpy(), p=res.pvalues.to_numpy()))
    coef["hr"], coef["low"], coef["high"] = np.exp(coef.estimate), np.exp(coef.estimate - 1.96 * coef.se), np.exp(coef.estimate + 1.96 * coef.se)
    coef.to_csv(OUT / "coefficients.csv", index=False)
    pd.DataFrame(sel).to_csv(OUT / "model_selection.csv", index=False)

    validation = validate(p, X, y, folds, a, b, np.random.default_rng(SEED))
    print(f"validation: {validation['cycles']} held-out cycles, observed {validation['observed_mean']} vs simulated "
          f"{validation['simulated_mean']} treatment weeks per cycle, 10-90 coverage {validation['coverage_10_90']}")

    case = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    case_rows = []
    for key, e in case.items():
        sid = int(e["locality_id"])
        if sid in sites.index:
            s = sites.loc[sid]
            case_rows.append(dict(key=key, name=e["name"], site=sid, po=int(s.po), weeks=int(s.weeks), observed=int(s.O),
                                  expected=r(s.E, 2), theta=r(s.theta, 3),
                                  low=r(stats.gamma.ppf(0.05, s["shape"], scale=1 / s.rate), 3),
                                  high=r(stats.gamma.ppf(0.95, s["shape"], scale=1 / s.rate), 3)))
        else:
            case_rows.append(dict(key=key, name=e["name"], site=sid, missing=True))
    model = dict(
        generated=datetime.now().strftime("%d.%m.%Y %H:%M"), link="cloglog", temperature_lag_weeks=lag, blocks=blocks,
        years=[int(v) for v in years], areas=[int(v) for v in areas], columns=list(X.columns),
        params=res.params.round(8).to_dict(), cov=np.round(res.cov_params().to_numpy(), 10).tolist(),
        cycle_week_bins=H.CYCLE_WEEK_BINS, cycle_week_labels=H.CYCLE_WEEK_LABELS, cycle_week_reference=H.CYCLE_REF,
        since_labels=H.SINCE_LABELS, since_reference=H.SINCE_REF,
        site_shape=r(a, 4), cycle_shape=r(b, 4),
        sites={int(i): dict(O=int(s.O), E=r(s.E, 4), theta=r(s.theta, 5), shape=r(s["shape"], 4), rate=r(s.rate, 4), po=int(s.po))
               for i, s in sites.iterrows()})
    (OUT / "model.json").write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")

    # Example: the site's own cycle (Naveide cycle 5, stocked 2022-09-05) with its observed
    # weeks, simulated with the full model and the site's own level.
    example = None
    ex_site, ex_start = 11611, pd.Timestamp("2022-09-05")
    cyc = panel.loc[panel.site.eq(ex_site)].groupby("cycle_key").date.min()
    keys = cyc.index[cyc.eq(ex_start)]
    if len(keys):
        g = p.loc[p.cycle_key.eq(keys[0])].sort_values("date")
        base, eff = H.split_eta(res.params, X.loc[g.index])
        s = sites.loc[ex_site]
        rng = np.random.default_rng(SEED)
        m = rng.gamma(s["shape"], 1 / s.rate, 2000) * rng.gamma(b, 1 / b, 2000)
        sim = H.simulate(base, eff, m, rng)
        tot = sim.sum(1)
        example = dict(site=ex_site, name="Naveide", start=str(ex_start.date()), weeks=len(g),
                       first_week=int(g.cycle_week.iloc[0]),
                       dates=g.date.dt.strftime("%Y-%m-%d").tolist(), observed=g.treated.astype(int).tolist(),
                       probability=sim.mean(0).round(4).tolist(), temperature=g[f"temp_lag{lag}"].round(2).tolist(),
                       spring=g.spring_limit.astype(int).tolist(),
                       total=dict(observed=int(g.treated.sum()), mean=r(tot.mean(), 2), p10=r(np.percentile(tot, 10), 1),
                                  p90=r(np.percentile(tot, 90), 1), pit=r(float((tot < g.treated.sum()).mean()), 3)),
                       hist=np.bincount(tot, minlength=41)[:41].tolist(),
                       examples=[sim[i].astype(int).tolist() for i in np.argsort(tot)[[200, 1000, 1800]]])
    # Descriptives for the report.
    by_month = p.groupby(p.date.dt.month).treated.mean()
    by_po = p.groupby("production_area_id").agg(weeks=("treated", "size"), share=("treated", "mean"), sites=("site", "nunique"))
    by_year = p.groupby("iso_year").treated.mean()
    report = dict(
        model={k: model[k] for k in ("generated", "link", "temperature_lag_weeks", "site_shape", "cycle_shape", "years", "areas")},
        flow=flow, lags=lag_rows, selection=sel, null_logloss=r(null, 6),
        coefficients=[dict(term=t, label=label(t), hr=r(h, 4), low=r(lo, 4), high=r(hi, 4), p=r(pv, 6), estimate=r(e, 6))
                      for t, h, lo, hi, pv, e in zip(coef.term, coef.hr, coef.low, coef.high, coef.p, coef.estimate)],
        n=len(p), sites=int(p.site.nunique()), cycles=int(p.cycle_key.nunique()), clusters=int(p.cell.nunique()),
        treated_share=r(y.mean(), 4), treated_weeks=int(y.sum()),
        by_month=[r(by_month.get(m, np.nan), 4) for m in range(1, 13)], months=MONTHS,
        by_po=[dict(po=int(i), weeks=int(row.weeks), share=r(row.share, 4), sites=int(row.sites)) for i, row in by_po.iterrows()],
        by_year=[dict(year=int(i), share=r(v, 4)) for i, v in by_year.items()],
        theta_hist=np.histogram(sites.theta, bins=20, range=(0.4, 2.0))[0].tolist(),
        case_sites=case_rows, validation=validation, example=example)
    payload = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    REPORT.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload), encoding="utf-8")
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
