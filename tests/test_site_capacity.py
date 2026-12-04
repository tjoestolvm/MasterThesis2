"""The site limit on standing biomass is the site's own licensed capacity, set per cycle."""
import pandas as pd
import pytest

from run_all import cycle_config


def row(**changes):
    values = dict(locality_id=12345, site_cages=4, site_mtb_t=1560.0)
    values.update(changes)
    return pd.Series(values)


def test_cycle_uses_the_sites_licensed_capacity():
    assert cycle_config(row()).site_mab_kg == pytest.approx(1_560_000)
    assert cycle_config(row(site_mtb_t=3600.0)).site_mab_kg == pytest.approx(3_600_000)


def test_site_without_capacity_is_not_run():
    with pytest.raises(ValueError, match="licensed site capacity"):
        cycle_config(row(site_mtb_t=float("nan")))
