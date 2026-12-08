"""Price biological quantities into a weekly ledger for one repeating production cycle.

The cycle runs from stocking (time 0) through harvest and the site's fallow period.
Variable costs follow the biology file; labour, maintenance and capital accrue in
every week of the cycle, including fallow; energy (pumping, air) only while fish
are in the sea. Each infrastructure component is
converted to an equal annual capital charge over its own economic life, then to
an equivalent weekly charge. Licensed capacity (MTB) is charged on standing
biomass in production weeks only: the cap applies per holder and production area,
so fallow weeks free MTB for the holder's other sites.
"""
from collections import defaultdict
import numpy as np
import pandas as pd
from .metrics import annuity_factor, weekly_from_annual, discount, equivalent_annual
from .parameters import value

CATEGORIES = ["feed", "smolts", "treatments", "harvest", "other_operating", "labour",
              "infrastructure_capital", "infrastructure_operation", "licence", "well_boat", "lice_prevention"]
# Treatment cost per kg treated by category (Walde et al. 2023, and the average methods);
# in-feed and baths of unidentified product at the medicinal price.
PRICED_AS = {"feed": "medicinal", "unresolved": "medicinal"}
# A technology also carries the per-cage components of its base technology.
BASE = {"submerged": "conventional"}


def components(params, prefix):
    """{component: (investment NOK, economic life years)} for parameters under prefix."""
    found = defaultdict(dict)
    for name in params:
        if name.startswith(prefix):
            component, field = name[len(prefix):].split(".")
            found[component][field] = value(params, name)
    return {k: (v["investment_nok"], v["economic_life_years"]) for k, v in found.items()}


def cage_components(params, technology):
    """{component: (investment NOK, life years)} per cage of a technology, with those of its base technology."""
    own = components(params, f"{technology}.per_cage.")
    base = BASE.get(technology)
    return {**components(params, f"{base}.per_cage."), **own} if base else own


def annual_site_costs(params):
    """Annual capital charge and maintenance of the site components (feed barge, workboats).

    Site components serve several cohorts; one cohort carries its share.
    """
    r = value(params, "discount_rate_real_annual")
    share = value(params, "site_cost_share_per_cohort")
    site_items = components(params, "site.")
    capital = share * sum(i * annuity_factor(r, n) for i, n in site_items.values())
    maintenance = share * (sum(i for i, _ in site_items.values())
                           * value(params, "site_maintenance_share_of_investment_per_year"))
    return capital, maintenance


def annual_plant_costs(plant, params):
    """Annual capital charge, maintenance and energy (full-year operation) for one cohort's plant,
    without the site components (annual_site_costs).
    """
    r = value(params, "discount_rate_real_annual")
    capital, maintenance, energy = 0.0, 0.0, 0.0
    for technology, cages in plant:
        items = cage_components(params, technology)
        capital += cages * sum(i * annuity_factor(r, n) for i, n in items.values())
        maintenance += (cages * sum(i for i, _ in items.values())
                        * value(params, f"{technology}.maintenance_share_of_investment_per_year"))
        energy += (cages * value(params, f"{technology}.energy_kwh_per_cage_year")
                   * value(params, "electricity_price_nok_per_kwh"))
    return capital, maintenance, energy


def annual_labour(plant, params):
    """Technology-specific extra staffing for one cohort: its share of the site's extra staff.

    Base staffing follows output instead (labour_round_tonnes_per_fte, see ledger).
    """
    fte = value(params, "site_cost_share_per_cohort") * sum(
        value(params, f"{t}.extra_fte_per_site") for t in {t for t, _ in plant})
    return fte * value(params, "labour_cost_nok_per_fte")


def stage_sites(rows, plant, production, cycle, nursery_fallow):
    """[(plant, occupied weeks, production weeks)] per site used by one cohort.

    A staged cohort uses two plants: the nursery from stocking through its own fallow
    between batches (nursery_fallow weeks), and the grow-out cages from transfer through
    harvest and the site's fallow. Each is charged only while this cohort occupies it, so
    the nursery's idle time serves other cohorts. A single-stage cohort uses one unit for
    the whole cycle. The site components are not part of the plants: both units stand at
    the same site and share its feed barge and workboats (see ledger).
    """
    stage = rows["stage"] if "stage" in rows else pd.Series("full_cycle", index=rows.index)
    nursery = int(stage.eq("nursery").sum())
    if not nursery:
        return [(plant, range(1, cycle + 1), range(1, production + 1))]
    if len(plant) != 2:
        raise ValueError("A staged cohort needs one nursery and one grow-out installation")
    return [([plant[0]], range(1, min(nursery + int(nursery_fallow), cycle) + 1), range(1, nursery + 1)),
            ([plant[1]], range(nursery + 1, cycle + 1), range(nursery + 1, production + 1))]


def ledger(rows, plant, params, fallow_weeks, cut_capacity_t=0.0):
    """Weekly costs by category and round-weight harvest for one scenario's repeating cycle.

    cut_capacity_t: capacity cut by the traffic-light system held by the site's licence holder in
    its production area (tonnes; data/sites/cycles.csv, from the licence register). The cut capacity
    may be used only in units meeting the closed-unit conditions, within the holder's biomass cap
    (produksjonsområdeforskriften §§ 14-15): in each week a qualifying unit holds up to this many
    tonnes on cut capacity, with no MTB charge, and the rest on ordinary capacity.
    """
    r = value(params, "discount_rate_real_annual")
    rows = rows.sort_values("week_index").reset_index(drop=True)
    production, cycle = len(rows), len(rows) + int(fallow_weeks)
    # One array per item over times 0 (stocking) .. cycle (end of the fallow); week t ends at time t.
    book = {c: np.zeros(cycle + 1) for c in [*CATEGORIES, "round_kg", "standing_biomass_t", "protected_mtb_t"]}
    book["smolts"][0] = rows.smolts_stocked.sum() * value(params, "smolt_price_nok_per_fish")
    weeks = slice(1, production + 1)
    # Harvest in round weight (whole fish equivalent, NS 9417): the unit of every per-kg cost and price.
    round_kg = rows.harvested_live_biomass_kg.to_numpy() / value(params, "live_per_round_weight")
    book["feed"][weeks] = rows.feed_kg.to_numpy() * value(params, "feed_price_nok_per_kg")
    def week_price(categories):
        return max((value(params, f"treatment_cost_nok_per_kg_treated.{PRICED_AS.get(c, c)}")
                    for c in categories.split(" | ") if c), default=0.0)
    week_price = rows.treatment_categories.fillna("").map(week_price)
    book["treatments"][weeks] = rows.treated_biomass_kg.to_numpy() * week_price.to_numpy()
    book["round_kg"][weeks] = round_kg
    book["harvest"][weeks] = round_kg * value(params, "harvest_cost_nok_per_kg_round")
    book["other_operating"][weeks] = round_kg * (value(params, "other_operating_cost_nok_per_kg_round")
                                                 + value(params, "insurance_nok_per_kg_round"))
    # Well-boat moves: the transfer from the nursery and the split into more cages.
    book["well_boat"][weeks] = rows.moved_biomass_kg.to_numpy() * value(params, "well_boat_cost_nok_per_kg_moved")
    sites = stage_sites(rows, plant, production, cycle, value(params, "nursery_fallow_weeks"))
    # Preventive lice measures (cleaner fish, lice skirts) per kg round weight, on the share of the cohort's
    # growth that takes place in units using them (open nets); closed units do not need them.
    uses = [max(value(params, f"{t}.uses_preventive_lice_measures") for t, _ in site_plant)
            for site_plant, _, _ in sites]
    if len(sites) == 2:
        transferred = float(rows.loc[rows.stage.eq("nursery"), "moved_biomass_kg"].sum())
        harvested = float(rows.harvested_live_biomass_kg.sum())
        gains = [transferred - float(rows.biomass_start_kg.iloc[0]), harvested - transferred]
        open_share = sum(u * g for u, g in zip(uses, gains)) / sum(gains)
    else:
        open_share = uses[0]
    book["lice_prevention"][weeks] = round_kg * value(params, "preventive_lice_cost_nok_per_kg_round") * open_share
    # A perpetual licence costs its forgone return: price x r per tonne-year held.
    standing_t = rows.biomass_start_kg.to_numpy() / 1000
    protected = np.zeros(production)
    for site_plant, _, site_production in sites:
        if any(value(params, f"{t}.meets_closed_unit_conditions") for t, _ in site_plant):
            in_unit = [w - 1 for w in site_production]
            protected[in_unit] = np.minimum(standing_t[in_unit], cut_capacity_t)
    book["standing_biomass_t"][weeks] = standing_t
    book["protected_mtb_t"][weeks] = protected
    book["licence"][weeks] = (standing_t - protected) * weekly_from_annual(
        value(params, "mtb_price_nok_per_tonne") * r, r)
    # The site components (feed barge, workboats) are charged once, from stocking through the site's
    # fallow, whichever unit holds the fish: the nursery and the grow-out cages share them.
    site_capital, site_maintenance = annual_site_costs(params)
    book["infrastructure_capital"][1:cycle + 1] += weekly_from_annual(site_capital, r)
    book["infrastructure_operation"][1:cycle + 1] += weekly_from_annual(site_maintenance, r)
    for site_plant, occupied, site_production in sites:
        capital, maintenance, energy = annual_plant_costs(site_plant, params)
        book["labour"][occupied] += weekly_from_annual(annual_labour(site_plant, params), r)
        book["infrastructure_capital"][occupied] += weekly_from_annual(capital, r)
        book["infrastructure_operation"][occupied] += weekly_from_annual(maintenance, r)
        book["infrastructure_operation"][site_production] += weekly_from_annual(energy, r)
    # Base staffing follows output: round-weight harvest per year of the (grow-out) unit's
    # occupancy divided by the industry's tonnes per FTE.
    growout_weeks = sites[-1][1]
    round_t = round_kg.sum() / 1000
    fte = round_t * 52 / len(growout_weeks) / value(params, "labour_round_tonnes_per_fte")
    book["labour"][growout_weeks] += weekly_from_annual(fte * value(params, "labour_cost_nok_per_fte"), r)
    # Output is counted per year of the (grow-out) site's occupancy.
    site_occupied = np.zeros(cycle + 1, dtype=bool)
    site_occupied[growout_weeks] = True
    phase = ["stocking"] + ["production"] * production + ["fallow"] * int(fallow_weeks)
    return pd.DataFrame(dict(time_weeks=np.arange(cycle + 1), phase=phase, **book, site_occupied=site_occupied))


def evaluate(book, params):
    """Levelised cost per kg round weight (total and by category), annual output and EAV per price."""
    r = value(params, "discount_rate_real_annual")
    df = discount(book.time_weeks.to_numpy(), r)
    pv_kg = float((book.round_kg * df).sum())
    pv = {c: float((book[c] * df).sum()) for c in CATEGORIES}
    # A cohort repeats when its (grow-out) site is free again.
    cycle_weeks = int(book.site_occupied.sum())
    out = dict(cycle_weeks=cycle_weeks, production_weeks=int(book.phase.eq("production").sum()),
               round_t_per_cycle=book.round_kg.sum() / 1000,
               round_t_per_year=book.round_kg.sum() / 1000 * 52 / cycle_weeks,
               pv_cost_nok=sum(pv.values()), pv_round_kg=pv_kg)
    # MTB productivity: live harvest per tonne-year of standing biomass (production weeks).
    mtb_tonne_years = float(book.standing_biomass_t.sum()) / 52
    out["mtb_tonne_years"] = mtb_tonne_years
    out["protected_mtb_tonne_years"] = float(book.protected_mtb_t.sum()) / 52
    out["live_t_per_mtb_tonne_year"] = (book.round_kg.sum() / 1000 * value(params, "live_per_round_weight")
                                        / mtb_tonne_years if mtb_tonne_years > 0 else np.nan)
    harvested = pv_kg > 0
    out["status"] = "harvested" if harvested else "not_harvested"
    for c in CATEGORIES:
        out[f"lcop_{c}"] = pv[c] / pv_kg if harvested else np.nan
    out["lcop_nok_per_kg_round"] = sum(pv.values()) / pv_kg if harvested else np.nan
    for price in value(params, "price_scenarios_nok_per_kg_round"):
        npv = price * pv_kg - sum(pv.values()) if harvested else np.nan
        out[f"eav_mnok_per_year_at_{price:g}"] = equivalent_annual(npv, r, cycle_weeks) / 1e6
    return out
