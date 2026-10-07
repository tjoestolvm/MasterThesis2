"""Revised stage 1 model: sample rules and estimator equivalences."""
import numpy as np
import pandas as pd
import pytest

from src.analysis import stage1_model as M


@pytest.fixture(scope="module")
def t():
    return M.assemble()


def test_nonconventional_localities_never_enter_the_sample(t):
    noncon = pd.read_csv(M.PROC / "nonconventional_sites.csv", encoding="utf-8-sig")
    excluded = set(noncon.loc[noncon["excluded"], "site_nr"])
    assert {33757, 10216, 30076, 39777} <= excluded           # Ocean Farm 1, Aquatraz, Havfarm 1
    assert not noncon.loc[noncon["tier"] == 3, "excluded"].any()
    for outcome in M.OUTCOMES:
        assert not t.loc[M.sample(t, outcome), "site_nr"].isin(excluded).any()


def test_sample_size(t):
    assert M.sample(t, "treat").sum() == 3961 and t.loc[M.sample(t, "treat"), "site_nr"].nunique() == 895


def test_lice_exposure_form_equals_weighted_mean_model(t):
    import statsmodels.api as sm
    d = t[M.sample(t, "lice")]
    X = sm.add_constant(d[list(M.PREDICTORS)].astype(float))
    weighted = sm.GLM(d["lice_af_mean_counted"], X, family=sm.families.Poisson(),
                      var_weights=d["n_weeks_lice_counted"]).fit()
    exposure = sm.GLM(d["lice_af_sum_counted"], X, family=sm.families.Poisson(),
                      offset=np.log(d["n_weeks_lice_counted"])).fit()
    assert np.allclose(weighted.params, exposure.params, rtol=1e-8)


def test_other_only_weeks_exist_only_after_reporting_change(t):
    by_year = t.groupby("iso_year")["n_trtrec_weeks_other_only"].sum()
    assert by_year.loc[[2021, 2022, 2023]].eq(0).all() and by_year.loc[[2024, 2025]].gt(0).all()
    assert (t["n_trtrec_weeks_other_only"] <= t["n_trtrec_weeks_fish"]).all()
