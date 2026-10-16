"""Stage 1 report: the regression of lice burden on site characteristics, as one page.

    python run_stage1_report.py

Re-estimates the stage 1 model from the committed stage 1 data (stage1/data/processed;
stage1/src/analysis/stage1_model.py, unchanged) and writes
outputs/economics/stage1_report.html next to economic_report.html: the data and sample,
the model formula with the estimated numbers, the rate ratios and robustness checks, the
explanatory power of the model (deviance and rate R2, adjusted, and out of sample), the
model extended with latitude, a calculator that applies either formula to any site, and
observed against predicted burden at the case sites of the cost model. No data are downloaded.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parent
STAGE1 = ROOT / "stage1"
sys.path.insert(0, str(STAGE1))   # stage 1 imports its own package as `src.analysis`
from src.analysis import stage1_figures as F  # noqa: E402
from src.analysis import stage1_model as S  # noqa: E402

OUT = ROOT / "outputs/economics/stage1_report.html"
TEMPLATE = ROOT / "src/economics/stage1_template.html"
TERMS = list(S.PREDICTORS)
LABELS = {"temp": "Temperatur", "sal": "Saltholdighet", "curr_log2": "Strømfart",
          "kernel_active": "Nabotetthet", "lat": "Breddegrad", "cleaner_fish": "Rensefisk satt ut"}
UNITS = {"temp": "per 1 °C", "sal": "per enhet", "curr_log2": "per dobling", "kernel_active": "per gårdsekvivalent",
         "lat": "per 1°", "cleaner_fish": "ja mot nei"}
OUTCOME_LABELS = {"treat": "Behandlingsuker", "lice": "Voksne hunnlus per fisk"}
MODEL_LABELS = {"Main": "Hovedmodell", "R1 excl. 'other' weeks": "R1: uten «annen behandling»",
                "R2 + latitude": "R2: + breddegrad", "R3 + cleaner fish": "R3: + rensefisk"}
DESC_LABELS = {"Treatment weeks per fish week": "Behandlingsuker per uke med fisk",
               "Adult female lice per fish": "Voksne hunnlus per fisk", "Weeks with fish": "Uker med fisk",
               "Temperature (°C)": "Temperatur (°C)", "Salinity": "Saltholdighet",
               "Current speed (m/s)": "Strømfart (m/s)", "Neighbour density": "Nabotetthet",
               "Latitude (°N)": "Breddegrad (°N)", "Cleaner fish stocked (share)": "Rensefisk satt ut (andel)"}
FLOW_LABELS = {"Locality-years in the population (2021-2025)": "Lokalitetsår i populasjonen (2021–2025)",
               "with fish reported at least one week": "med fisk rapportert minst én uke",
               "with all covariates": "med alle forklaringsvariabler",
               "excluding non-conventional production": "uten lokaliteter med annen teknologi enn åpen merd"}


def r(x, d=6):
    return None if x is None or not np.isfinite(x) else round(float(x), d)


# Model variants shown in the report: key -> (outcome, terms, label).
VARIANTS = {"treat": ("treat", TERMS, "Hovedmodell"), "lice": ("lice", TERMS, "Hovedmodell"),
            "treat_lat": ("treat", [*TERMS, "lat"], "Med breddegrad"),
            "lice_lat": ("lice", [*TERMS, "lat"], "Med breddegrad")}
CV_FOLDS, CV_SEED = 5, 20261016


def deviance(y, mu):
    """Poisson deviance; y may be non-integer (lice sums)."""
    y, mu = np.asarray(y, float), np.asarray(mu, float)
    return float(2 * np.sum(np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0) - (y - mu)))


def design(d, terms):
    X = pd.concat([d[terms].astype(float),
                   pd.get_dummies(d["iso_year"], prefix="year", drop_first=True, dtype=float)], axis=1)
    return sm.add_constant(X)


def fit_measures(d, outcome, terms, res):
    """Explanatory power of a fitted model.

    Deviance R2 (pseudo-R2): 1 - D/D0, where D0 is the deviance of a model with only a
    constant and the same exposure; adjusted: 1 - (D/(n-k-1)) / (D0/(n-1)).
    Rate R2: the ordinary R2 of the observed against the predicted rate (per week with
    fish, or per counted week), weighted by exposure; adjusted the usual way.
    Out-of-sample deviance R2: each locality predicted by a model estimated without it
    (5 folds of localities).
    """
    o = S.OUTCOMES[outcome]
    y = d[o["y"]].astype(float).to_numpy()
    w = d[o["exposure"]].astype(float).to_numpy()
    off = np.log(w)
    mu = res.fittedvalues.to_numpy()
    null = sm.GLM(y, np.ones((len(y), 1)), family=sm.families.Poisson(), offset=off).fit()
    n, k = len(y), len(res.params) - 1
    D, D0 = deviance(y, mu), deviance(y, null.fittedvalues)
    rate, rate_hat = y / w, mu / w
    mean = np.sum(w * rate) / np.sum(w)
    r2_rate = 1 - np.sum(w * (rate - rate_hat) ** 2) / np.sum(w * (rate - mean) ** 2)
    X = design(d, terms)
    sites = d["site_nr"].unique()
    fold = dict(zip(sites, np.random.default_rng(CV_SEED).integers(0, CV_FOLDS, len(sites))))
    f = d["site_nr"].map(fold).to_numpy()
    pred = np.zeros(n)
    for j in range(CV_FOLDS):
        tr = f != j
        m = sm.GLM(y[tr], X[tr], family=sm.families.Poisson(), offset=off[tr]).fit()
        pred[~tr] = m.predict(X[~tr], offset=off[~tr])
    adj = lambda r2: 1 - (1 - r2) * (n - 1) / (n - k - 1)
    return dict(n=n, k=k, deviance=r(D, 1), null_deviance=r(D0, 1), r2_dev=r(1 - D / D0),
                r2_dev_adj=r(1 - (D / (n - k - 1)) / (D0 / (n - 1))), r2_rate=r(r2_rate), r2_rate_adj=r(adj(r2_rate)),
                r2_dev_cv=r(1 - deviance(y, pred) / D0), aic=r(res.aic, 1))


def ceilings(t, outcome):
    """How much any model of fixed site characteristics could explain.

    site: deviance R2 of a model with a constant per locality and year effects, an upper
    bound (in sample, so somewhat too high) for every characteristic that is fixed at a
    locality. noise: expected deviance R2 of a model that knows each locality-year's true
    rate, when outcomes are Poisson counts around it (simulated from the site model); only
    for the count outcome (treatment weeks).
    """
    o = S.OUTCOMES[outcome]
    d = t[S.sample(t, outcome)]
    y = d[o["y"]].astype(float).to_numpy()
    w = d[o["exposure"]].astype(float).to_numpy()
    off = np.log(w)
    D0 = deviance(y, sm.GLM(y, np.ones((len(y), 1)), family=sm.families.Poisson(), offset=off).fit().fittedvalues)
    X = sm.add_constant(pd.concat([pd.get_dummies(d["site_nr"], prefix="s", drop_first=True, dtype=float),
                                   pd.get_dummies(d["iso_year"], prefix="y", drop_first=True, dtype=float)], axis=1))
    mu = sm.GLM(y, X, family=sm.families.Poisson(), offset=off).fit().fittedvalues.to_numpy()
    out = dict(site=r(1 - deviance(y, mu) / D0), noise=None)
    if outcome == "treat":
        rng = np.random.default_rng(CV_SEED)
        sims = []
        for _ in range(50):
            ys = rng.poisson(mu).astype(float)
            sims.append(1 - deviance(ys, mu) / deviance(ys, ys.sum() / w.sum() * w))
        out["noise"] = r(float(np.mean(sims)))
    return out


def fitted(t, key):
    outcome, terms, label = VARIANTS[key]
    d = t[S.sample(t, outcome)]
    res = S.fit(d, outcome, terms)
    names = list(res.params.index)
    draws = np.random.default_rng(F.SEED).multivariate_normal(res.params, res.cov_params(), 2000)
    se = res.bse
    return d, dict(
        outcome=outcome, label=label, terms=terms, fit=fit_measures(d, outcome, terms, res),
        params={k: r(res.params[k]) for k in names}, se={k: r(se[k]) for k in names},
        p={k: r(res.pvalues[k], 8) for k in names}, names=names,
        draws=[[r(v, 5) for v in row] for row in draws],
        n=int(res.nobs), sites=int(d["site_nr"].nunique()), clusters=int(d["cell"].nunique()),
        scale=F.UNITS[outcome][1],
        median={k: r(d[k].median()) for k in terms},
        p10={k: r(d[k].quantile(.1)) for k in terms}, p90={k: r(d[k].quantile(.9)) for k in terms},
        range={k: [r(d[k].quantile(.005)), r(d[k].quantile(.995))] for k in terms})


def case_sites(t, models):
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    rows = []
    for key, entry in sites.items():
        g = t[(t.site_nr == entry["locality_id"]) & S.sample(t, "treat")].sort_values("iso_year")
        for _, x in g.iterrows():
            pred = {}
            for m in ("treat", "treat_lat"):
                p = models[m]["params"]
                eta = (p["const"] + sum(p[k] * x[k] for k in models[m]["terms"])
                       + p.get(f"year_{int(x.iso_year)}", 0.0))
                pred[m] = r(x.n_weeks_fish_reported * np.exp(eta), 3)
            rows.append(dict(site=key, name=entry["name"], locality_id=int(entry["locality_id"]),
                             year=int(x.iso_year), weeks_fish=int(x.n_weeks_fish_reported),
                             treat_weeks=int(x.n_trtrec_weeks_fish), predicted=pred["treat"],
                             predicted_lat=pred["treat_lat"], lat=r(x.lat, 3),
                             lice=r(x.lice_af_mean_counted, 4), temp=r(x.temp, 3), sal=r(x.sal, 3),
                             curr_cm=r(100 * 2 ** x.curr_log2, 2), kernel=r(x.kernel_active, 3),
                             production_area=int(x.production_area_id) if pd.notna(x.production_area_id) else None))
    return rows


def main():
    t = S.assemble()
    models, samples = {}, {}
    for key in VARIANTS:
        samples[key], models[key] = fitted(t, key)
    robust, _ = S.models(t)
    robustness = [dict(outcome=x.outcome, model=x.model, term=x.term, rr=r(x.rate_ratio), lo=r(x.ci_low),
                       hi=r(x.ci_high), p=r(x.p_value, 8)) for x in robust.itertuples()]
    flow = [dict(step=FLOW_LABELS.get(x.step, x.step), locality_years=int(x.locality_years),
                 localities=int(x.localities)) for x in S.sample_flow(t).itertuples()]
    desc = [dict(variable=DESC_LABELS.get(x.variable, x.variable), mean=r(x.mean, 3), sd=r(x.std, 3),
                 min=r(x.min, 3), median=r(x.median, 3), max=r(x.max, 3)) for x in S.descriptives(t).itertuples()]
    years = sorted(int(y) for y in samples["treat"]["iso_year"].unique())
    data = dict(models=models, ceilings={o: ceilings(t, o) for o in S.OUTCOMES}, robustness=robustness, flow=flow, descriptives=desc, years=years,
                cases=case_sites(t, models), labels=LABELS, units=UNITS, outcome_labels=OUTCOME_LABELS,
                model_labels=MODEL_LABELS, terms=TERMS,
                generated=pd.Timestamp.now().strftime("%d.%m.%Y %H:%M"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    OUT.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload), encoding="utf-8")
    for o, m in models.items():
        f = m["fit"]
        print(f"{o:10s}", {k: round(float(np.exp(m["params"][k])), 3) for k in m["terms"]},
              f"R2 dev {f['r2_dev']:.3f} (adj {f['r2_dev_adj']:.3f}), R2 rate {f['r2_rate']:.3f} "
              f"(adj {f['r2_rate_adj']:.3f}), out-of-sample {f['r2_dev_cv']:.3f}")
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
