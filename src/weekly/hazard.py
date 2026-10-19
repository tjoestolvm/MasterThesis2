"""Fase 1 weekly model: discrete-time hazard of a treatment week.

    P(treated in week t) = 1 - exp(-exp(eta_t + u_site + e_cycle))

cloglog link, so exp(coefficient) is a hazard ratio (a multiplicative effect on the
weekly treatment rate), comparable with the rate ratios of chapter 5. eta_t holds the
weekly and site covariates; u_site and e_cycle are the site's and the cycle's own level:

- u_site: empirical Bayes. Given the fitted model without site effects, site i has
  O_i treatment weeks against E_i expected. With a gamma(a, a) prior on the site's hazard
  multiplier theta_i, O_i ~ negative binomial(E_i, a) and the posterior is
  gamma(O_i + a, E_i + a): mean (O_i + a) / (E_i + a). a is estimated by maximum
  likelihood over sites. A site with little history is pulled towards 1 (its production
  area and covariates); a site with long history keeps close to its own record.
- e_cycle: the same construction one level down (cycles within sites, against
  E_ic x theta_i), giving the spread between a light and a heavy cycle at the same site.
  The simulator draws a cycle multiplier from gamma(b, b) for every future.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import optimize, special

CYCLE_WEEK_BINS = [0, 4, 12, 26, 39, 52, 65, 78, 999]
CYCLE_WEEK_LABELS = ["1-4", "5-12", "13-26", "27-39", "40-52", "53-65", "66-78", "79+"]
SINCE_BINS = [0, 1, 2, 4, 8, 16, 999]
SINCE_LABELS = ["1", "2", "3-4", "5-8", "9-16", "17+"]
CYCLE_REF, SINCE_REF = "13-26", "none"
SITE_TERMS = ["sal", "curr_log2", "kernel_active"]

# Nested model specifications: (name, blocks)
SPECS = [
    ("M0 område + år", []),
    ("M1 + sesong og vårgrense", ["season", "spring"]),
    ("M2 + temperatur", ["season", "spring", "temp"]),
    ("M3 + uker siden utsett", ["season", "spring", "temp", "cycle"]),
    ("M4 + uker siden forrige behandling", ["season", "spring", "temp", "cycle", "since"]),
    ("M5 + lokalitetens miljø (steg 1)", ["season", "spring", "temp", "cycle", "since", "site"]),
]


def categories(p):
    cw = pd.cut(p.cycle_week, CYCLE_WEEK_BINS, labels=CYCLE_WEEK_LABELS, right=True).astype(str)
    since = pd.cut(p.weeks_since_treatment, SINCE_BINS, labels=SINCE_LABELS, right=True).astype(object)
    since = since.where(p.weeks_since_treatment.notna(), SINCE_REF).astype(str)
    return cw, since


def dummies(series, prefix, levels, ref):
    return pd.DataFrame({f"{prefix}[{l}]": (series == l).astype(float) for l in levels if l != ref}, index=series.index)


def design(p, blocks, lag, years, areas):
    """Design matrix (with constant) for the given blocks; `years` and `areas` fix the
    dummy columns (first level is the reference)."""
    X = [pd.DataFrame({"const": 1.0}, index=p.index),
         pd.DataFrame({f"år[{y}]": (p.iso_year == y).astype(float) for y in years[1:]}, index=p.index),
         pd.DataFrame({f"PO[{int(a)}]": (p.production_area_id == a).astype(float) for a in areas[1:]}, index=p.index)]
    if "season" in blocks:
        ang = 2 * np.pi * p.week_of_year / 52.0
        X.append(pd.DataFrame({"sesong_sin": np.sin(ang), "sesong_cos": np.cos(ang)}, index=p.index))
    if "spring" in blocks:
        X.append(pd.DataFrame({"vårgrense": p.spring_limit.astype(float)}, index=p.index))
    if "temp" in blocks:
        X.append(pd.DataFrame({"temperatur": p[f"temp_lag{lag}"]}, index=p.index))
    cw, since = categories(p)
    if "cycle" in blocks:
        X.append(dummies(cw, "uker_siden_utsett", CYCLE_WEEK_LABELS, CYCLE_REF))
    if "since" in blocks:
        X.append(dummies(since, "uker_siden_behandling", SINCE_LABELS + [SINCE_REF], SINCE_REF))
    if "site" in blocks:
        X.append(p[SITE_TERMS].astype(float))
    return pd.concat(X, axis=1)


def fit(y, X, groups=None):
    family = sm.families.Binomial(link=sm.families.links.CLogLog())
    model = sm.GLM(y, X, family=family)
    if groups is None:
        return model.fit()
    return model.fit(cov_type="cluster", cov_kwds={"groups": groups})


def predict(res, X):
    eta = np.clip(X.to_numpy() @ res.params.to_numpy(), -30, 5)
    return 1 - np.exp(-np.exp(eta))


def logloss(y, p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def site_folds(sites, k, seed):
    u = np.unique(sites)
    fold = dict(zip(u, np.random.default_rng(seed).integers(0, k, len(u))))
    return np.array([fold[s] for s in sites])


def cross_validate(p, blocks, lag, years, areas, folds):
    """Out-of-sample predictions with sites held out (no site effect for held-out sites)."""
    y = p.treated.to_numpy(float)
    X = design(p, blocks, lag, years, areas)
    pred = np.zeros(len(p))
    for f in np.unique(folds):
        tr = folds != f
        res = fit(y[tr], X[tr])
        pred[~tr] = predict(res, X[~tr])
    return pred


def nb_shape(O, E):
    """ML shape a of a gamma(a, a) multiplier: O ~ NB(mean E, shape a)."""
    O, E = np.asarray(O, float), np.asarray(E, float)
    keep = E > 0
    O, E = O[keep], E[keep]

    def nll(log_a):
        a = np.exp(log_a)
        ll = (special.gammaln(O + a) - special.gammaln(a) - special.gammaln(O + 1)
              + a * np.log(a / (a + E)) + O * np.log(E / (a + E)))
        return -ll.sum()
    r = optimize.minimize_scalar(nll, bounds=(-6, 8), method="bounded")
    return float(np.exp(r.x))


def site_and_cycle_effects(p, expected):
    """Empirical Bayes site multipliers and the cycle-level gamma shape."""
    d = p.assign(E=expected)
    s = d.groupby("site").agg(O=("treated", "sum"), E=("E", "sum"), weeks=("treated", "size"), po=("production_area_id", "first"))
    a = nb_shape(s.O, s.E)
    s["theta"] = (s.O + a) / (s.E + a)
    s["shape"], s["rate"] = s.O + a, s.E + a
    c = d.groupby(["site", "cycle_key"]).agg(O=("treated", "sum"), E=("E", "sum"), weeks=("treated", "size")).reset_index()
    c["E_site"] = c.E * c.site.map(s.theta)
    b = nb_shape(c.O, c.E_site)
    return s, a, c, b


SINCE_RANGES = [(1, 1), (2, 2), (3, 4), (5, 8), (9, 16), (17, 10 ** 6)]


def split_eta(params, X):
    """(base linear predictor without the weeks-since-treatment terms, their effects by
    label). The simulator recomputes weeks since treatment from its own draws."""
    since_cols = [c for c in X.columns if c.startswith("uker_siden_behandling[")]
    base = X.drop(columns=since_cols).to_numpy() @ params.drop(since_cols).to_numpy()
    effects = {lab: float(params.get(f"uker_siden_behandling[{lab}]", 0.0)) for lab in SINCE_LABELS}
    return base, effects


def simulate(base_eta, since_effects, multipliers, rng):
    """Treatment weeks for len(multipliers) draws over the weeks of `base_eta`.

    Each week: weeks since the last simulated treatment -> its effect; hazard
    multiplier x exp(eta); Bernoulli draw. Returns a bool array (draws x weeks)."""
    m = np.asarray(multipliers, float)
    draws, n = len(m), len(base_eta)
    last = np.full(draws, -1)  # no treatment yet in this cycle
    out = np.zeros((draws, n), bool)
    for k in range(n):
        since = np.where(last == -1, -1, k - last)
        eff = np.zeros(draws)
        for lab, (lo, hi) in zip(SINCE_LABELS, SINCE_RANGES):
            eff[(since >= lo) & (since <= hi)] = since_effects[lab]
        prob = 1 - np.exp(-m * np.exp(np.clip(base_eta[k] + eff, -30, 5)))
        hit = rng.random(draws) < prob
        out[:, k] = hit
        last = np.where(hit, k, last)
    return out
