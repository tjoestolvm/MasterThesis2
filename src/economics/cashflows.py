"""Price biological quantities into a weekly ledger for one repeating production cycle.

The cycle runs from stocking (time 0) through harvest and the site's fallow period.
Variable costs follow the biology file; labour, maintenance and capital accrue in
every week of the cycle, including fallow; energy (pumping, air) only while fish
are in the sea. Each infrastructure component is
converted to an equal annual capital charge over its own economic life, then to
an equivalent weekly charge.
"""
from collections import defaultdict
import numpy as np
import pandas as pd
from .metrics import annuity_factor, weekly_from_annual, discount, equivalent_annual
from .parameters import value

CATEGORIES = ["feed", "smolts", "treatments", "harvest", "other_operating", "labour",
              "infrastructure_capital", "infrastructure_operation"]
# A technology also carries the per-cage components of its base technology.
BASE = {"submerged": "conventional"}


def infrastructure(manifest):
    """{scenario_id: [(technology, cages), ...]} from a biology run manifest."""
    configs = manifest["effective_model_configs"]
    out = {}
    for s in manifest["strategies"]:
        sid = s["scenario_id"]
        if s["technology"] == "staged":
            out[sid] = [(s["nursery"]["technology"], configs[sid]["nursery"]["cages"]),
                        (s["growout"]["technology"], configs[sid]["growout"]["cages"])]
        else:
            out[sid] = [(s["technology"], configs[sid]["cages"])]
    return out


def components(params, prefix):
    """{component: (investment NOK, economic life years)} for parameters under prefix."""
    found = defaultdict(dict)
    for name in params:
        if name.startswith(prefix):
            component, field = name[len(prefix):].split(".")
            found[component][field] = value(params, name)
    return {k: (v["investment_nok"], v["economic_life_years"]) for k, v in found.items()}


def cage_components(params, technology):
    own = components(params, f"{technology}.per_cage.")
    base = BASE.get(technology)
    return {**components(params, f"{base}.per_cage."), **own} if base else own


def annual_plant_costs(plant, params):
    """Annual capital charge, maintenance and energy (full-year operation) for one site's plant."""
    r = value(params, "discount_rate_real_annual")
    site_items = components(params, "site.")
    capital = sum(i * annuity_factor(r, n) for i, n in site_items.values())
    maintenance = (sum(i for i, _ in site_items.values())
                   * value(params, "site_maintenance_share_of_investment_per_year"))
    energy = 0.0
    for technology, cages in plant:
        items = cage_components(params, technology)
        capital += cages * sum(i * annuity_factor(r, n) for i, n in items.values())
        maintenance += (cages * sum(i for i, _ in items.values())
                        * value(params, f"{technology}.maintenance_share_of_investment_per_year"))
        energy += (cages * value(params, f"{technology}.energy_kwh_per_cage_year")
                   * value(params, "electricity_price_nok_per_kwh"))
    return capital, maintenance, energy


def annual_labour(plant, params):
    """Base site staffing plus each distinct technology's extra staffing."""
    fte = value(params, "site_fte") + sum(value(params, f"{t}.extra_fte_per_site") for t in {t for t, _ in plant})
    return fte * value(params, "labour_cost_nok_per_fte")


def ledger(rows, plant, params, fallow_weeks):
    """Weekly costs by category and gutted harvest for one scenario's repeating cycle."""
    r = value(params, "discount_rate_real_annual")
    rows = rows.sort_values("week_index").reset_index(drop=True)
    production, cycle = len(rows), len(rows) + int(fallow_weeks)
    book = pd.DataFrame(0.0, index=range(cycle + 1), columns=[*CATEGORIES, "gutted_kg"])
    book.insert(0, "time_weeks", range(cycle + 1))  # 0 = stocking, t = end of week t
    book.insert(1, "phase", ["stocking"] + ["production"] * production + ["fallow"] * int(fallow_weeks))
    book.loc[0, "smolts"] = rows.smolts_stocked.sum() * value(params, "smolt_price_nok_per_fish")
    weeks = range(1, production + 1)
    gutted = rows.harvested_live_biomass_kg.to_numpy() * value(params, "live_to_gutted_yield")
    book.loc[weeks, "feed"] = rows.feed_kg.to_numpy() * value(params, "feed_price_nok_per_kg")
    book.loc[weeks, "treatments"] = (rows.treated_cages.to_numpy()
                                     * value(params, "treatment_cost_nok_per_cage_treatment"))
    book.loc[weeks, "gutted_kg"] = gutted
    book.loc[weeks, "harvest"] = gutted * value(params, "harvest_cost_nok_per_kg_gutted")
    book.loc[weeks, "other_operating"] = gutted * (value(params, "other_operating_cost_nok_per_kg_gutted")
                                                   + value(params, "insurance_nok_per_kg_gutted"))
    every_week = range(1, cycle + 1)
    capital, maintenance, energy = annual_plant_costs(plant, params)
    book.loc[every_week, "labour"] = weekly_from_annual(annual_labour(plant, params), r)
    book.loc[every_week, "infrastructure_capital"] = weekly_from_annual(capital, r)
    book.loc[every_week, "infrastructure_operation"] = weekly_from_annual(maintenance, r)
    book.loc[weeks, "infrastructure_operation"] += weekly_from_annual(energy, r)
    return book


def evaluate(book, params):
    """Levelised cost per kg gutted (total and by category), annual output and EAV per price."""
    r = value(params, "discount_rate_real_annual")
    df = discount(book.time_weeks.to_numpy(), r)
    pv_kg = float((book.gutted_kg * df).sum())
    pv = {c: float((book[c] * df).sum()) for c in CATEGORIES}
    cycle_weeks = int(book.time_weeks.max())
    out = dict(cycle_weeks=cycle_weeks, production_weeks=int(book.phase.eq("production").sum()),
               gutted_t_per_cycle=book.gutted_kg.sum() / 1000,
               gutted_t_per_year=book.gutted_kg.sum() / 1000 * 52 / cycle_weeks,
               pv_cost_nok=sum(pv.values()), pv_gutted_kg=pv_kg)
    harvested = pv_kg > 0
    out["status"] = "harvested" if harvested else "not_harvested"
    for c in CATEGORIES:
        out[f"lcop_{c}"] = pv[c] / pv_kg if harvested else np.nan
    out["lcop_nok_per_kg_gutted"] = sum(pv.values()) / pv_kg if harvested else np.nan
    for price in value(params, "price_scenarios_nok_per_kg_gutted"):
        npv = price * pv_kg - sum(pv.values()) if harvested else np.nan
        out[f"eav_mnok_per_year_at_{price:g}"] = equivalent_annual(npv, r, cycle_weeks) / 1e6
    return out
