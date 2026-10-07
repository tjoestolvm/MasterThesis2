"""
Tests for the RQ1 v1.0 estimation script.

The unit tests need no data. The data tests read data/processed/ (gitignored,
rebuilt by run_all.py) and are skipped when it is absent. None of these tests
touches the specification: they check that the script fits what
src/analysis/rq1_prespec.py says, on the samples it says, and that the committed
outputs are what the committed code produces.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from src.analysis import rq1_estimate as E
from src.analysis import rq1_prespec as P

HAVE_DATA = all(p.exists() for p in E.INPUTS.values())
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="data/processed not built")


# ---------------------------------------------------------------------------
# specification guards
# ---------------------------------------------------------------------------

def test_fingerprint_matches_preregistration():
    assert E.check_fingerprint() == P.SPEC_FINGERPRINT


def test_headline_family_is_the_ten_m1_core_coefficients():
    fam = P.INFERENCE["headline_family"]
    assert len(fam) == 10 and len(set(fam)) == 10
    assert {t for _, t in fam} == set(P.CORE)
    assert {o for o, _ in fam} == set(P.OUTCOMES)


def test_model_count():
    """17 model definitions; R6 (two of them) is treatment only, so 32 fits."""
    assert len(P.MODELS) == 17
    fits = sum(len(m.get("outcomes", list(P.OUTCOMES))) for m in P.MODELS)
    assert fits == 32


# ---------------------------------------------------------------------------
# strict flags
# ---------------------------------------------------------------------------

def test_strict_bool_rejects_missing():
    with pytest.raises(RuntimeError):
        E.strict_bool(pd.Series([True, None, False], dtype=object), "flag")


def test_strict_bool_accepts_text_booleans():
    s = E.strict_bool(pd.Series(["True", "False", True]), "flag")
    assert s.tolist() == [True, False, True]


def test_unique_by_site_rejects_conflicting_duplicates():
    df = pd.DataFrame({"site_nr": [1, 1], "x": [1.0, 2.0]})
    with pytest.raises(RuntimeError):
        E.unique_by_site(df, "t")
    same = pd.DataFrame({"site_nr": [1, 1], "x": [1.0, 1.0]})
    assert len(E.unique_by_site(same, "t")) == 1


# ---------------------------------------------------------------------------
# restricted cubic spline
# ---------------------------------------------------------------------------

def test_rcs3_is_zero_below_first_knot_and_linear_beyond_last():
    k = np.array([7.5, 9.6, 11.3])
    left = pd.Series(np.linspace(5.0, 7.5, 11))
    assert np.allclose(E.rcs3(left, k), 0.0)
    right = pd.Series(np.linspace(11.3, 15.0, 21))
    second_diff = np.diff(E.rcs3(right, k).to_numpy(), 2)
    assert np.allclose(second_diff, 0.0, atol=1e-10)


def test_rcs3_has_continuous_first_derivative_at_knots():
    k = np.array([7.5, 9.6, 11.3])
    h = 1e-6
    for x in k:
        f = lambda u: float(E.rcs3(pd.Series([u]), k).iloc[0])
        d_left = (f(x) - f(x - h)) / h
        d_right = (f(x + h) - f(x)) / h
        assert abs(d_left - d_right) < 1e-4


# ---------------------------------------------------------------------------
# Conley covariance
# ---------------------------------------------------------------------------

def test_conley_reduces_to_cluster_sandwich_when_clusters_are_far_apart():
    """With every locality >50 km from every other, the Bartlett kernel is the
    within-locality indicator, so R7 must equal the statsmodels cluster
    sandwich without its small-sample correction -- with an offset and with
    analytic weights, as in the two RQ1 outcomes."""
    rng = np.random.default_rng(0)
    G, n = 40, 5
    site = np.repeat(np.arange(G), n)
    d = pd.DataFrame({"site_nr": site, "lat": 60.0,
                      "lon": 2.0 * site})               # about 111 km apart
    X = pd.DataFrame({"const": 1.0, "x1": rng.normal(size=G * n),
                      "x2": rng.normal(size=G * n)})
    re = rng.normal(scale=0.4, size=G)[site]
    expo = rng.integers(5, 52, size=G * n).astype(float)
    mu = np.exp(-2.0 + 0.3 * X["x1"] - 0.2 * X["x2"] + re) * expo
    y = rng.poisson(mu).astype(float)
    w = rng.integers(1, 40, size=G * n).astype(float)
    for offset, weights in ((np.log(expo), None), (None, w)):
        res = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset,
                     var_weights=weights).fit(
            cov_type="cluster", cov_kwds={"groups": site, "use_correction": False})
        V = E.conley_cov(res, X, d, weights)
        assert np.allclose(np.sqrt(np.diag(V)), res.bse.to_numpy(), rtol=1e-6)


# ---------------------------------------------------------------------------
# data-dependent checks
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def table():
    return E.assemble()


@needs_data
def test_assemble_preserves_population_rows(table):
    b = pd.read_csv(E.INPUTS["site_year_burden"], encoding="utf-8-sig")
    n_pop = int(E.strict_bool(b["in_rq1_population"], "in_rq1_population").sum())
    assert len(table) == n_pop
    assert not table.duplicated(["site_nr", "iso_year"]).any()


@needs_data
def test_transformed_terms_are_finite(table):
    for term in P.TERMS:
        v = table[term].dropna()
        assert np.isfinite(v).all(), term


@needs_data
@pytest.mark.parametrize("outcome", list(P.OUTCOMES))
def test_samples_are_nested_and_exclude_unresolved(table, outcome):
    base = E.sample_mask(table, "base", outcome)
    depth = E.sample_mask(table, "depth", outcome)
    nytek = E.sample_mask(table, "nytek", outcome)
    assert not (depth & ~base).any()
    assert not (nytek & ~depth).any()
    assert not table.loc[base, "site_nr"].isin(P.NORKYST_UNRESOLVED).any()


@needs_data
@pytest.mark.parametrize("outcome", list(P.OUTCOMES))
def test_m1_reproduces_committed_coefficients(table, outcome):
    """Golden-file check: the committed M1 coefficients are what this code fits."""
    committed = pd.read_csv(E.OUT / "coefficients_long.csv")
    committed = committed[(committed["model"] == "M1_primary_national")
                          & (committed["outcome"] == outcome)].set_index("term")
    m1 = next(m for m in P.MODELS if m["id"] == "M1_primary_national")
    base = table[E.sample_mask(table, "base", outcome)]
    knots = np.percentile(base["temp"], [10, 50, 90])
    got = E.fit(m1, outcome, table, knots)["coefs"].set_index("term")
    assert list(got.index) == P.CORE
    np.testing.assert_allclose(got.loc[P.CORE, "beta"], committed.loc[P.CORE, "beta"],
                               rtol=1e-8)
    np.testing.assert_allclose(got.loc[P.CORE, "se"], committed.loc[P.CORE, "se"],
                               rtol=1e-8)


@needs_data
def test_diagnostics_and_estimation_assemble_the_same_predictors(table):
    """The two scripts assemble predictors separately; they must not drift apart."""
    diag_table = E.PROC / "rq1_predictor_table.csv"
    if not diag_table.exists():
        pytest.skip("run src/analysis/rq1_predictor_diagnostics.py first")
    dt = pd.read_csv(diag_table, encoding="utf-8-sig")
    m = table.merge(dt, on=["site_nr", "iso_year"], suffixes=("", "_diag"),
                    validate="one_to_one")
    assert len(m) == len(table)
    for col in ["temp3_mean_w1_40", "sal3_mean_w1_40", "strat_s15_minus_s3_w1_40",
                "curr3_mean_clim", "nn_dist_km", "nbr_kernel", "depth_median"]:
        a, b = m[col], m[f"{col}_diag"]
        assert (a.isna() == b.isna()).all(), col
        assert np.allclose(a.dropna(), b.dropna()), col
    # NYTEK: the estimation table applies the plausibility rule, the diagnostics
    # table does not, so compare where the estimation value survives it
    for col in P.PLAUSIBILITY_RULES:
        keep = m[col].notna()
        assert np.allclose(m.loc[keep, col], m.loc[keep, f"{col}_diag"]), col
