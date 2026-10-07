"""Operational runs may extend past observed fallowing; the extension must stay explicit."""
from types import SimpleNamespace
import pandas as pd
from scenarios.runner import extension_weeks


def site_frame():
    dates = list(pd.date_range("2023-01-02", periods=8, freq="7D")) + [pd.Timestamp("2023-03-06")]
    return pd.DataFrame(dict(date=dates, temperature_celsius=8.0, intervention_count=1,
                             intervention_methods="mekanisk behandling", intervention_notes="Omfang: hele lokaliteten",
                             intervention_products="", intervention_action_types=""))


def test_extension_is_consecutive_profile_covered_and_treatment_free():
    site = site_frame()
    cycle = SimpleNamespace(cycle_last_active_week=pd.Timestamp("2023-01-09"))
    profile = pd.DataFrame(dict(date=pd.date_range("2023-01-01", "2023-02-12")))
    ext = extension_weeks(site, profile, cycle, 52)
    # 16, 23, 30 Jan and 6 Feb are covered for all seven days; 13 Feb is not.
    assert list(ext.date) == list(pd.date_range("2023-01-16", periods=4, freq="7D"))
    assert ext.intervention_count.eq(0).all() and ext.intervention_methods.eq("").all()
    assert len(extension_weeks(site, profile, cycle, 2)) == 2
    assert extension_weeks(site, profile, cycle, 0).empty


def test_extension_stops_at_calendar_gap():
    site = site_frame()
    cycle = SimpleNamespace(cycle_last_active_week=pd.Timestamp("2023-02-13"))
    profile = pd.DataFrame(dict(date=pd.date_range("2023-01-01", "2023-12-31")))
    # 20 Feb is next; 6 Mar follows a missing week and must not be used.
    assert list(extension_weeks(site, profile, cycle, 52).date) == [pd.Timestamp("2023-02-20")]


def test_extension_stops_before_week_with_missing_profile_temperature():
    site = site_frame()
    cycle = SimpleNamespace(cycle_last_active_week=pd.Timestamp("2023-01-09"))
    profile = pd.DataFrame(dict(date=pd.date_range("2023-01-01", "2023-12-31"), meanTemp=8.0))
    profile.loc[profile.date.eq("2023-01-25"), "meanTemp"] = float("nan")
    # 16 Jan is complete; the week of 23 Jan contains a missing day.
    assert list(extension_weeks(site, profile, cycle, 52).date) == [pd.Timestamp("2023-01-16")]
