"""The Chapter 5 panel: sample flow and definitions (reads the committed simple/site_year.csv)."""
from pathlib import Path
import pandas as pd

PANEL = Path(__file__).resolve().parents[1] / "simple/site_year.csv"


def test_sample_flow():
    d = pd.read_csv(PANEL)
    assert (len(d), d.site_nr.nunique()) == (4877, 1013)
    s = d[d.weeks_with_fish > 0]
    assert (len(s), s.site_nr.nunique()) == (4204, 948)
    s = s.dropna(subset=["temp", "sal", "current", "nbr_density"])
    assert (len(s), s.site_nr.nunique()) == (4196, 946)
    s = s[s.conventional]
    assert (len(s), s.site_nr.nunique()) == (3961, 895)


def test_definitions():
    d = pd.read_csv(PANEL)
    assert d.year.between(2021, 2025).all() and not d.duplicated(["site_nr", "year"]).any()
    reported = d.dropna(subset=["treat_weeks"])  # a site-year without any lice report has no outcome
    assert (reported.treat_weeks <= reported.weeks_with_fish).all()
    assert (reported.treat_weeks_other_only <= reported.treat_weeks).all()
    assert d.cleaner_fish.isin([0, 1]).all()
