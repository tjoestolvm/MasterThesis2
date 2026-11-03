"""Shared test inputs: four weeks of treatment records and a two-depth PreventLice profile."""
from pathlib import Path
import sys
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # the run_*.py and build_site_inputs.py scripts


@pytest.fixture
def active():
    """Four weeks from 6 Jan 2020: mechanical, thermal + mechanical, nothing, mechanical."""
    return pd.DataFrame(dict(
        date=pd.date_range("2020-01-06", periods=4, freq="7D"), temperature_celsius=10,
        intervention_count=[1, 2, 0, 1],
        intervention_methods=["mekanisk", "termisk | mekanisk", "", "mekanisk"],
        intervention_notes=["hele lokaliteten", "hele lokaliteten | hele lokaliteten", "", "hele lokaliteten"],
        intervention_products="", intervention_action_types="ikke-medikamentell", beyond_observed_fallow=False))


@pytest.fixture
def profile():
    """30 weeks of daily profiles at 1 and 2 m: 10 C; copepodid density 1 at 1 m and 0.25 at 2 m."""
    days = pd.date_range("2020-01-06", periods=7 * 30)
    return pd.DataFrame([(d, z, 10., 1. if z == 1 else .25) for d in days for z in [1, 2]],
                        columns=["date", "depth", "meanTemp", "meanCopDensity"])
