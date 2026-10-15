"""Compact economic description of one rule, from which its ledger is rebuilt exactly for
any discount rate, economic lives, investments and unit-cost multipliers, without
simulating again (kombo 4: capex sliders per technology, lives and discount rate in the
report).

The skeleton keeps what does not depend on those choices:
  flows       NOK per week at base unit prices for the variable categories
              (feed, smolts, treatments, harvest, other operating, transfer);
  gutted_kg   kg gutted per week;
  licence_t   chargeable standing biomass (tonnes) per production week;
  sites       per site: plant [(technology, cages)], occupied and production weeks.
`price` rebuilds the ledger's present values and totals by cost group, mirroring
cashflows.ledger and cashflows.evaluate; tests check that the two agree. A cost group
belongs to one ledger category and scales with the product of its factors (sliders):
maintenance is a share of investment, so it scales with both the technology's capex
and the maintenance-and-energy factor.
"""
from .cashflows import BASE, cage_components, components, stage_sites
from .metrics import annuity_factor, weekly_from_annual
from .parameters import value

TECHNOLOGIES = ("conventional", "submerged", "semi_closed")
VARIABLE = ("feed", "smolts", "treatments", "harvest", "other_operating", "transfer")
FACTORS = ("feed", "smolts", "treatments", "harvest", "other_operating", "labour",
           "capex_conventional", "capex_submerged", "capex_semi_closed", "capex_site",
           "maintenance_energy", "licence", "transfer")
# group: (ledger category, factors it scales with)
GROUPS = {
    **{c: (c, (c,)) for c in VARIABLE},
    "labour": ("labour", ("labour",)),
    "licence": ("licence", ("licence",)),
    **{f"capital_{t}": ("infrastructure_capital", (f"capex_{t}",)) for t in (*TECHNOLOGIES, "site")},
    **{f"maintenance_{t}": ("infrastructure_operation", (f"capex_{t}", "maintenance_energy"))
       for t in (*TECHNOLOGIES, "site")},
    "energy": ("infrastructure_operation", ("maintenance_energy",)),
}


def basis(params):
    """Base economic inputs the skeleton is priced with. Items are investment components,
    keyed '<owner>.<component>'; a submerged cage reuses the conventional components."""
    items, tech_items = {}, {}
    for k, (i, n) in components(params, "site.").items():
        items[f"site.{k}"] = dict(investment=i, life=n)
    for t in TECHNOLOGIES:
        own = components(params, f"{t}.per_cage.")
        ids = []
        for k, (i, n) in cage_components(params, t).items():
            iid = f"{t if k in own else BASE[t]}.{k}"
            items[iid] = dict(investment=i, life=n)
            ids.append(iid)
        tech_items[t] = ids
    v = lambda k: value(params, k)
    return dict(
        r=v("discount_rate_real_annual"), items=items, tech_items=tech_items,
        site_items=[k for k in items if k.startswith("site.")],
        maintenance_share={**{t: v(f"{t}.maintenance_share_of_investment_per_year") for t in TECHNOLOGIES},
                           "site": v("site_maintenance_share_of_investment_per_year")},
        energy_kwh={t: v(f"{t}.energy_kwh_per_cage_year") for t in TECHNOLOGIES},
        electricity=v("electricity_price_nok_per_kwh"), site_fte=v("site_fte"),
        extra_fte={t: v(f"{t}.extra_fte_per_site") for t in TECHNOLOGIES},
        labour_cost=v("labour_cost_nok_per_fte"), mtb_price=v("mtb_price_nok_per_tonne"))


def _sparse(weeks, amounts, digits=2):
    return [[int(t), round(float(x), digits)] for t, x in zip(weeks, amounts) if x != 0]


def build(rows, plant, params, fallow_weeks, protected_t=0.0):
    """Skeleton of one rule from the same inputs as cashflows.ledger."""
    v = lambda k: value(params, k)
    rows = rows.sort_values("week_index").reset_index(drop=True)
    production, cycle = len(rows), len(rows) + int(fallow_weeks)
    weeks = range(1, production + 1)
    gutted = rows.harvested_live_biomass_kg.to_numpy() * v("live_to_gutted_yield")
    stage = rows["stage"] if "stage" in rows else None
    nursery = int(stage.eq("nursery").sum()) if stage is not None else 0
    flows = dict(
        feed=_sparse(weeks, rows.feed_kg.to_numpy() * v("feed_price_nok_per_kg")),
        smolts=_sparse([0], [rows.smolts_stocked.sum() * v("smolt_price_nok_per_fish")]),
        treatments=_sparse(weeks, rows.treated_cages.to_numpy() * v("treatment_cost_nok_per_cage_treatment")),
        harvest=_sparse(weeks, gutted * v("harvest_cost_nok_per_kg_gutted")),
        other_operating=_sparse(weeks, gutted * (v("other_operating_cost_nok_per_kg_gutted")
                                                 + v("insurance_nok_per_kg_gutted"))),
        transfer=(_sparse([nursery], [v("transfer_cost_nok_per_transfer")])
                  if stage is not None and stage.eq("growout").any() else []))
    sites = stage_sites(rows, plant, production, cycle)
    standing = rows.biomass_start_kg.to_numpy() / 1000
    qualifying = [0.0] * production
    for site_plant, _, site_production in sites:
        if any(v(f"{t}.meets_closed_unit_conditions") for t, _ in site_plant):
            for w in site_production:
                qualifying[w - 1] = standing[w - 1]
    chargeable = [s - min(q, protected_t) for s, q in zip(standing, qualifying)]
    span = lambda r: [r.start, r.stop - 1]
    return dict(cycle_weeks=cycle, flows=flows, gutted_kg=_sparse(weeks, gutted),
                licence_t=_sparse(weeks, chargeable, 4),
                sites=[dict(plant=[[t, int(c)] for t, c in site_plant], occupied=span(occupied),
                            production=span(site_production)) for site_plant, occupied, site_production in sites])


def factor_product(group, multipliers):
    out = 1.0
    for f in GROUPS[group][1]:
        out *= multipliers.get(f, 1.0) if multipliers else 1.0
    return out


def price(skel, b, multipliers=None):
    """Present value and undiscounted total per cost group, PV of kg gutted and cycle weeks.

    b: basis(params), possibly with another discount rate, lives or investments.
    multipliers: {factor: multiplier} (1 when missing)."""
    r = b["r"]
    df = lambda t: (1.0 + r) ** (-t / 52.0)
    pv = {g: 0.0 for g in GROUPS}
    total = {g: 0.0 for g in GROUPS}
    for c, flows in skel["flows"].items():
        for t, x in flows:
            pv[c] += x * df(t)
            total[c] += x
    weekly = weekly_from_annual(1.0, r)        # weekly payment per NOK per year

    def add(group, annual, span):
        a, z = span
        if z < a or annual == 0:
            return
        w = annual * weekly
        pv[group] += w * sum(df(t) for t in range(a, z + 1))
        total[group] += w * (z - a + 1)

    for t, tonnes in skel["licence_t"]:
        x = tonnes * b["mtb_price"] * r * weekly
        pv["licence"] += x * df(t)
        total["licence"] += x
    items = b["items"]
    capital = lambda ids: sum(items[i]["investment"] * annuity_factor(r, items[i]["life"]) for i in ids)
    invested = lambda ids: sum(items[i]["investment"] for i in ids)
    for site in skel["sites"]:
        plant = [tuple(x) for x in site["plant"]]
        occupied, production = site["occupied"], site["production"]
        add("capital_site", capital(b["site_items"]), occupied)
        add("maintenance_site", invested(b["site_items"]) * b["maintenance_share"]["site"], occupied)
        fte = b["site_fte"] + sum(b["extra_fte"][t] for t in {t for t, _ in plant})
        add("labour", fte * b["labour_cost"], occupied)
        for t, cages in plant:
            ids = b["tech_items"][t]
            add(f"capital_{t}", cages * capital(ids), occupied)
            add(f"maintenance_{t}", cages * invested(ids) * b["maintenance_share"][t], occupied)
            add("energy", cages * b["energy_kwh"][t] * b["electricity"], production)
    scale = {g: factor_product(g, multipliers) for g in GROUPS}
    pv = {g: pv[g] * scale[g] for g in GROUPS}
    total = {g: total[g] * scale[g] for g in GROUPS}
    pv_kg = sum(x * df(t) for t, x in skel["gutted_kg"])
    return dict(pv=pv, total=total, pv_gutted_kg=pv_kg, cycle_weeks=skel["cycle_weeks"],
                pv_cost=sum(pv.values()), total_cost=sum(total.values()))


def by_category(per_group):
    """Sum a {group: amount} dict into ledger categories."""
    out = {}
    for g, x in per_group.items():
        c = GROUPS[g][0]
        out[c] = out.get(c, 0.0) + x
    return out
