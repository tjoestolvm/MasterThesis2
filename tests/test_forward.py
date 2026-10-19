"""Kombo 5: weekly panel, hazard simulation, environment bootstrap and synthetic inputs."""
import numpy as np
import pandas as pd
import pytest

from aquaculture_model import ModelConfig
from aquaculture_model.treatments import aggregate_treatment_effect, treatment_events
from forward.engine import site_frame
from forward.environment import Environment, iso_week
from weekly import hazard as H
from weekly.panel import add_cycles

CFG = ModelConfig()


def weeks(site, pattern, treated=(), start="2021-01-04"):
    """pattern: 'F' fish, '.' no fish, one character per week; treated: week indices."""
    d = pd.DataFrame(dict(site=site, date=pd.date_range(start, periods=len(pattern), freq="7D"),
                          fish=[c == "F" for c in pattern], temp=8.0))
    d["treated"] = 0
    d.loc[list(treated), "treated"] = 1
    return d


def test_cycles_need_an_observed_stocking_and_count_weeks_since_treatment():
    w = weeks(1, "FFF....FFFFFFFFF....FF", treated=(9, 12))
    c = add_cycles(w)
    known = c.loc[c.cycle.ge(1)]
    # The first run starts with the data (stocking unknown) and is left out.
    assert known.date.min() == pd.Timestamp("2021-01-04") + pd.Timedelta(weeks=7)
    first = known.loc[known.cycle.eq(1)]
    assert first.cycle_week.tolist() == list(range(1, 10))
    # Treated in cycle weeks 3 and 6: weeks since treatment is the state before the week.
    assert np.allclose(first.weeks_since_treatment.fillna(-1).tolist()[:7], [-1, -1, -1, 1, 2, 3, 1])


def test_simulation_is_rare_with_low_risk_and_episodes_raise_the_risk():
    rng = np.random.default_rng(1)
    low = H.simulate(np.full(52, -8.0), {l: 0.0 for l in H.SINCE_LABELS}, np.ones(2000), rng)
    assert low.mean() < 0.002
    base = np.full(52, -3.0)
    calm = H.simulate(base, {l: 0.0 for l in H.SINCE_LABELS}, np.ones(2000), rng).sum(1).mean()
    episodic = H.simulate(base, {l: 1.5 for l in H.SINCE_LABELS}, np.ones(2000), rng).sum(1).mean()
    assert episodic > 2 * calm


def test_negative_binomial_shape_is_recovered():
    rng = np.random.default_rng(2)
    E = rng.uniform(5, 30, 4000)
    theta = rng.gamma(10, 1 / 10, 4000)
    O = rng.poisson(E * theta)
    assert H.nb_shape(O, E) == pytest.approx(10, rel=0.25)


def profile(years=(2020, 2021, 2022), depths=(1, 3, 5, 15, 35)):
    days = pd.date_range(f"{years[0]}-01-01", f"{years[-1]}-12-31", freq="D")
    rng = np.random.default_rng(3)
    noise = np.repeat(rng.normal(0, 1, len(days) // 7 + 1), 7)[:len(days)]
    rows = [pd.DataFrame(dict(date=days, depth=z, meanTemp=9 + 4 * np.sin(2 * np.pi * (days.dayofyear - 120) / 365) * (1 - z / 60) + noise,
                              meanCopDensity=0.01 / z)) for z in depths]
    return pd.concat(rows, ignore_index=True)


def test_bootstrap_keeps_the_season_and_all_depths_from_the_same_weeks():
    env = Environment(profile())
    dates = pd.date_range("2026-08-31", periods=60, freq="7D")
    idx = env.draw(dates, np.random.default_rng(4))
    assert len(idx) == 60
    d = np.abs(env.woy[idx] - iso_week(dates))
    # Within a block the historical weeks run on, so the drift from the target week of year
    # is at most the season window plus the block length.
    assert np.minimum(d, 53 - d).max() <= 3 + 8
    temp, cop = env.series(dates, idx, warming=0.5)
    assert temp.shape == (60, len(env.depths)) and cop.shape == temp.shape
    plain, _ = env.series(dates, idx)
    assert np.allclose(temp - plain, 0.5)
    prof = env.profile(dates, temp, cop)
    assert len(prof) == 60 * 7 * len(env.depths)


def test_synthetic_week_is_read_by_the_biology_as_an_observed_treatment():
    template = pd.DataFrame(dict(locality_id=[11611], locality_name=["x"], date=[pd.Timestamp("2020-01-06")],
                                 temperature_celsius=[7.0], intervention_count=[0], intervention_methods=[""],
                                 adult_female_lice=[0.2], is_fallow=[False]))
    dates = pd.date_range("2022-09-05", periods=4, freq="7D")
    fields = dict(intervention_count=[0, 1, 0, 0], intervention_methods=["", "termisk behandling", "", ""],
                  intervention_notes=["", "Omfang: hele lokaliteten", "", ""], intervention_products=[""] * 4,
                  intervention_action_types=["", "ikke-medikamentell", "", ""])
    f = site_frame(dates, fields, np.full(4, np.nan), template)
    events = treatment_events(f.iloc[1], CFG)
    assert [e["mortality_category"] for e in events] == ["thermal"]
    assert aggregate_treatment_effect(events, CFG)["coverage"] == 1.0
    assert treatment_events(f.iloc[0], CFG) == []
