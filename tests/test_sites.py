"""Every registered comparison site must resolve to consistent inputs."""
import json
from dataclasses import replace
from pathlib import Path
import pandas as pd
import pytest
from aquaculture_model import ModelConfig
from aquaculture_model.io import load_site_data

ROOT = Path(__file__).resolve().parents[1]
SITES = json.loads((ROOT/'config/sites.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('key', sorted(SITES))
def test_site_entry_resolves(key):
    entry = SITES[key]
    assert entry['name'] and entry['provenance']
    for field in ('lusedata', 'preventlice', 'setup'):
        assert (ROOT/entry[field]).is_file(), field
    setup = json.loads((ROOT/entry['setup']).read_text(encoding='utf-8'))
    # The registry owns the locality ID so a setup cannot point at another site.
    assert 'locality_id' not in setup
    cfg = replace(ModelConfig(), locality_id=entry['locality_id'], **setup)
    site = load_site_data(ROOT/entry['lusedata'], cfg.locality_id)
    assert site.locality_id.eq(entry['locality_id']).all()
    profile = pd.read_csv(ROOT/entry['preventlice'], nrows=5)
    assert {'date', 'depth', 'meanTemp'} <= set(profile.columns)


def test_kaholmen_uses_register_mab_with_shared_comparison_setup():
    nav = json.loads((ROOT/SITES['naveide']['setup']).read_text(encoding='utf-8'))
    kah = json.loads((ROOT/SITES['kaholmen']['setup']).read_text(encoding='utf-8'))
    assert kah['site_mab_kg'] == 3_900_000
    assert {k: kah[k] for k in ('initial_fish', 'cages', 'site_cages')} == nav
