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
# Treatment cost per kg treated by method (Walde et al. 2023) or average method; in-feed and
# baths of unidentified product at the medicinal price.
TREATMENT_PRICE = {"thermal": "thermal", "mechanical": "mechanical", "freshwater": "freshwater",
                   "hydrogen_peroxide": "hydrogen_peroxide", "medicinal": "medicinal", "feed": "medicinal",
                   "unresolved": "medicinal", "nonmedicinal_average": "nonmedicinal_average",
                   "national_average": "national_average"}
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
    own = components(params, f"{technology}.per_cage.")
    base = BASE.get(technology)
    return {**components(params, f"{base}.per_cage."), **own} if base else own


def annual_plant_costs(plant, params):
    """Annual capital charge, maintenance and energy (full-year operation) for one cohort's plant.

    Site components (feed barge, workboat) serve several cohorts; one cohort carries its share.
    """
    r = value(params, "discount_rate_real_annual")
    share = value(params, "site_cost_share_per_cohort")
    site_items = components(params, "site.")
    capital = share * sum(i * annuity_factor(r, n) for i, n in site_items.values())
    maintenance = share * (sum(i for i, _ in site_items.values())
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
    """Technology-specific extra staffing for one cohort: its share of the site's extra staff.

    Base staffing follows output instead (labour_round_tonnes_per_fte, see ledger).
    """
    fte = value(params, "site_cost_share_per_cohort") * sum(
        value(params, f"{t}.extra_fte_per_site") for t in {t for t, _ in plant})
    return fte * value(params, "labour_cost_nok_per_fte")


def stage_sites(rows, plant, production, cycle, nursery_fallow=0):
    """[(plant, occupied weeks, production weeks)] per site used by one cohort.

    A staged cohort uses two plants: the nursery from stocking through its own fallow
    between batches (nursery_fallow weeks), and the grow-out cages from transfer through
    harvest and the site's fallow. Each is charged only while this cohort occupies it, so
    the nursery's idle time serves other cohorts. A single-stage cohort uses one unit for
    the whole cycle.
    """
    stage = rows["stage"] if "stage" in rows else pd.Series("full_cycle", index=rows.index)
    nursery = int(stage.eq("nursery").sum())
    if not nursery:
        return [(plant, range(1, cycle + 1), range(1, production + 1))]
    if len(plant) != 2:
        raise ValueError("A staged cohort needs one nursery and one grow-out installation")
    fallow = cycle - production
    return [([plant[0]], range(1, min(nursery + int(nursery_fallow), cycle) + 1), range(1, nursery + 1)),
            ([plant[1]], range(nursery + 1, cycle + 1), range(nursery + 1, production + 1))]


def ledger(rows, plant, params, fallow_weeks, red_cut_share=0.0):
    """Weekly costs by category and gutted harvest for one scenario's repeating cycle.

    red_cut_share: share of licensed capacity cut in a red production area. The cut capacity
    belongs to each licence and may be used only in units meeting the closed-unit conditions
    (produksjonsområdeforskriften §§ 14-15). A qualifying unit uses the cut capacity of the
    licences behind its own biomass, share / (1 - share) of it, with no MTB charge (lower bound).
    """
    r = value(params, "discount_rate_real_annual")
    rows = rows.sort_values("week_index").reset_index(drop=True)
    production, cycle = len(rows), len(rows) + int(fallow_weeks)
    book = pd.DataFrame(0.0, index=range(cycle + 1),
                        columns=[*CATEGORIES, "gutted_kg", "standing_biomass_t", "protected_mtb_t"])
    book.insert(0, "time_weeks", range(cycle + 1))  # 0 = stocking, t = end of week t
    book.insert(1, "phase", ["stocking"] + ["production"] * production + ["fallow"] * int(fallow_weeks))
    book["site_occupied"] = False
    book.loc[0, "smolts"] = rows.smolts_stocked.sum() * value(params, "smolt_price_nok_per_fish")
    weeks = range(1, production + 1)
    gutted = rows.harvested_live_biomass_kg.to_numpy() * value(params, "live_to_gutted_yield")
    book.loc[weeks, "feed"] = rows.feed_kg.to_numpy() * value(params, "feed_price_nok_per_kg")
    price = {k: value(params, f"treatment_cost_nok_per_kg_treated.{v}") for k, v in TREATMENT_PRICE.items()}
    week_price = rows.treatment_categories.fillna("").map(
        lambda text: max([price[c.strip()] for c in text.split("|") if c.strip() in price], default=0.0))
    book.loc[weeks, "treatments"] = rows.treated_biomass_kg.to_numpy() * week_price.to_numpy()
    book.loc[weeks, "gutted_kg"] = gutted
    book.loc[weeks, "harvest"] = gutted * value(params, "harvest_cost_nok_per_kg_gutted")
    book.loc[weeks, "other_operating"] = gutted * (value(params, "other_operating_cost_nok_per_kg_gutted")
                                                   + value(params, "insurance_nok_per_kg_gutted"))
    # Well-boat moves: the transfer from the nursery and the split into more cages.
    book.loc[weeks, "well_boat"] = rows.moved_biomass_kg.to_numpy() * value(params, "well_boat_cost_nok_per_kg_moved")
    sites = stage_sites(rows, plant, production, cycle, value(params, "nursery_fallow_weeks"))
    # Preventive lice measures (cleaner fish, lice skirts) per kg gutted, on the share of the cohort's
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
    book.loc[weeks, "lice_prevention"] = gutted * value(params, "preventive_lice_cost_nok_per_kg_gutted") * open_share
    # A perpetual licence costs its forgone return: price x r per tonne-year held.
    standing_t = rows.biomass_start_kg.to_numpy() / 1000
    qualifying = pd.Series(0.0, index=weeks)
    for site_plant, _, site_production in sites:
        if any(value(params, f"{t}.meets_closed_unit_conditions") for t, _ in site_plant):
            qualifying.loc[site_production] = standing_t[[w - 1 for w in site_production]]
    protected = (qualifying * red_cut_share / (1 - red_cut_share)).to_numpy()
    book.loc[weeks, "standing_biomass_t"] = standing_t
    book.loc[weeks, "protected_mtb_t"] = protected
    book.loc[weeks, "licence"] = (standing_t - protected) * weekly_from_annual(
        value(params, "mtb_price_nok_per_tonne") * r, r)
    for site_plant, occupied, site_production in sites:
        capital, maintenance, energy = annual_plant_costs(site_plant, params)
        book.loc[occupied, "labour"] += weekly_from_annual(annual_labour(site_plant, params), r)
        book.loc[occupied, "infrastructure_capital"] += weekly_from_annual(capital, r)
        book.loc[occupied, "infrastructure_operation"] += weekly_from_annual(maintenance, r)
        book.loc[site_production, "infrastructure_operation"] += weekly_from_annual(energy, r)
    # Base staffing follows output: round-weight harvest per year of the (grow-out) unit's
    # occupancy divided by the industry's tonnes per FTE.
    occupied = sites[-1][1]
    round_t = rows.harvested_live_biomass_kg.sum() / value(params, "live_per_round_weight") / 1000
    fte = round_t * 52 / len(occupied) / value(params, "labour_round_tonnes_per_fte")
    book.loc[occupied, "labour"] += weekly_from_annual(fte * value(params, "labour_cost_nok_per_fte"), r)
    # Output is counted per year of the (grow-out) site's occupancy.
    book.loc[occupied, "site_occupied"] = True
    return book


def evaluate(book, params):
    """Levelised cost per kg gutted (total and by category), annual output and EAV per price."""
    r = value(params, "discount_rate_real_annual")
    df = discount(book.time_weeks.to_numpy(), r)
    pv_kg = float((book.gutted_kg * df).sum())
    pv = {c: float((book[c] * df).sum()) for c in CATEGORIES}
    # A cohort repeats when its (grow-out) site is free again.
    cycle_weeks = int(book.site_occupied.sum())
    out = dict(cycle_weeks=cycle_weeks, production_weeks=int(book.phase.eq("production").sum()),
               gutted_t_per_cycle=book.gutted_kg.sum() / 1000,
               gutted_t_per_year=book.gutted_kg.sum() / 1000 * 52 / cycle_weeks,
               pv_cost_nok=sum(pv.values()), pv_gutted_kg=pv_kg)
    # MTB productivity: live harvest per tonne-year of standing biomass (production weeks).
    mtb_tonne_years = float(book.standing_biomass_t.sum()) / 52
    out["mtb_tonne_years"] = mtb_tonne_years
    out["protected_mtb_tonne_years"] = float(book.protected_mtb_t.sum()) / 52
    out["live_t_per_mtb_tonne_year"] = (book.gutted_kg.sum() / 1000 / value(params, "live_to_gutted_yield")
                                        / mtb_tonne_years if mtb_tonne_years > 0 else np.nan)
    harvested = pv_kg > 0
    out["status"] = "harvested" if harvested else "not_harvested"
    for c in CATEGORIES:
        out[f"lcop_{c}"] = pv[c] / pv_kg if harvested else np.nan
    out["lcop_nok_per_kg_gutted"] = sum(pv.values()) / pv_kg if harvested else np.nan
    for price in value(params, "price_scenarios_nok_per_kg_gutted"):
        npv = price * pv_kg - sum(pv.values()) if harvested else np.nan
        out[f"eav_mnok_per_year_at_{price:g}"] = equivalent_annual(npv, r, cycle_weeks) / 1e6
    return out
