"""Red-area scenario: the holder's cut capacity used in the site's closed unit (biology unchanged).

The traffic-light system has cut capacity in production areas 3-5 (produksjonsområdeforskriften § 9).
The cut belongs to each licence and may be used in closed units meeting § 15, within the holder's
biomass cap (§ 14). The base case gives no site this capacity (red_area_cut_capacity_share = 0 in
config/economics/production_areas.json). This scenario gives every site in areas 3-5 the full cut
capacity of its largest licence holder (holder_cut_capacity_t in data/sites/cycles.csv): the case of
the holder's first closed unit. The capacity table shows how many closed units the cut capacity of
each area can carry, so how few sites the scenario can apply to at once.

Reprices the economic input of each compared cycle in areas 3-5 (results/simulation/runs/cycles/<key>/
economic_input.csv, written by run_all.py) without and with the cut capacity.

Writes:
  results/simulation/runs/red_area.csv        per cycle and strategy: LCOP base and scenario, share of
                                              tonne-years on cut capacity, closed unit's mean standing biomass
  results/simulation/red_area_by_area.csv     per area, site level: closed-unit gap and cheapest system,
                                              base and scenario
  results/simulation/red_area_capacity.csv    per area: holders with cut capacity, total cut, closed units
                                              it carries at the closed unit's median standing biomass
  results/simulation/tables/red_area.tex      both, as the thesis table

    python run_red_area.py [--workers N]
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.parameters import load_parameters
from economics.sensitivity import costs
from build_site_inputs import holder_cuts
from results.tables import pct, write
from run_all import PARAMETER_FILES, RUNS, complete_cycles, cycle_config, load_all_strategies, plant

AREAS = (3, 4, 5)  # the areas cut by the traffic-light system (register December 2026)
OUT = ROOT / "results/simulation"
SINGLE = ["conventional", "submerged", "semi_closed"]


def reprice(row):
    """LCOP of every strategy of one cycle without and with the holder's cut capacity."""
    row = pd.Series(row)
    cfg = cycle_config(row)
    plants = {s.scenario_id: plant(s, cfg) for s in load_all_strategies()}
    rows = pd.read_csv(RUNS / "cycles" / row.key / "economic_input.csv")
    params, cut = load_parameters(*PARAMETER_FILES), float(row.holder_cut_capacity_t)
    base, red = costs(rows, plants, params, 0.0), costs(rows, plants, params, cut)
    closed = rows.loc[rows.scenario_id.eq("semi_closed"), "biomass_start_kg"]
    return pd.DataFrame([dict(key=row.key, locality_id=int(row.locality_id), production_area=int(row.production_area_code),
                              holder_cut_capacity_t=cut, scenario_id=sid,
                              lcop_base=base[sid]["lcop_nok_per_kg_round"], lcop_red_area=red[sid]["lcop_nok_per_kg_round"],
                              cut_share_of_tonne_years=red[sid]["protected_mtb_tonne_years"] / red[sid]["mtb_tonne_years"],
                              closed_unit_mean_standing_t=closed.mean() / 1000)
                         for sid in plants])


def by_area(data):
    """Site level (mean over a site's cycles): closed-unit gap and the cheapest single system, base and scenario."""
    out = []
    for case in ("base", "red_area"):
        wide = data.pivot_table(index=["production_area", "locality_id", "key"], columns="scenario_id", values=f"lcop_{case}")
        site = wide[SINGLE].sub(wide["conventional"], axis=0).groupby(level=["production_area", "locality_id"]).mean()
        cheapest = site.idxmin(axis=1)
        for area, g in site.groupby(level="production_area"):
            c = cheapest.loc[g.index].value_counts(normalize=True).reindex(SINGLE, fill_value=0) * 100
            out.append(dict(production_area=area, case=case, sites=len(g),
                            closed_gap_median=g.semi_closed.median(), submerged_gap_median=g.submerged.median(),
                            **{f"cheapest_{s}_percent": c[s] for s in SINGLE}))
    table = pd.DataFrame(out)
    closed = data[data.scenario_id.eq("semi_closed")].groupby(["production_area", "locality_id"])
    extra = pd.DataFrame({"sites_with_cut": closed.holder_cut_capacity_t.max().gt(0).groupby(level=0).sum(),
                          "median_cut_t": closed.holder_cut_capacity_t.max().groupby(level=0).median(),
                          "median_cut_share_of_tonne_years": closed.cut_share_of_tonne_years.mean().groupby(level=0).median()})
    return table.merge(extra, left_on="production_area", right_index=True).round(3)


def capacity(data):
    """Per area: holders with cut capacity, total cut, and the closed units it carries."""
    cut, _ = holder_cuts()
    unit = data[data.scenario_id.eq("semi_closed")].closed_unit_mean_standing_t.median()
    sites = data.groupby("production_area").locality_id.nunique()
    out = []
    for area in AREAS:
        held = [v for (a, _), v in cut.items() if a == area and v > 0]
        out.append(dict(production_area=area, holders_with_cut=len(held), total_cut_t=sum(held),
                         closed_unit_median_standing_t=unit, closed_units_carried=sum(held) / unit,
                         compared_sites=int(sites.get(area, 0))))
    return pd.DataFrame(out).round(1)


def table(areas, cap, path):
    """The thesis table: per area, the scenario against the base case and the cut capacity available."""
    body = []
    for area in AREAS:
        a = areas[areas.production_area.eq(area)].set_index("case")
        c = cap[cap.production_area.eq(area)].iloc[0]
        cheap = {k: " / ".join(pct(a.loc[k, f"cheapest_{s}_percent"] / 100) for s in SINGLE) for k in ("base", "red_area")}
        body.append(f"PO{area} & {int(a.loc['base', 'sites'])} & {a.loc['base', 'median_cut_t']:,.0f} & "
                    f"{pct(a.loc['base', 'median_cut_share_of_tonne_years'])} & {a.loc['base', 'closed_gap_median']:+.1f} & "
                    f"{a.loc['red_area', 'closed_gap_median']:+.1f} & {cheap['base']} & {cheap['red_area']} & "
                    f"{int(c.holders_with_cut)} & {c.total_cut_t:,.0f} & {c.closed_units_carried:.0f} \\\\")
    write(path, "Red-area scenario: the closed unit uses the cut capacity of the site's largest licence holder, against "
          "the base case without it. K: holder's cut capacity, median across sites; on K: share of the closed unit's "
          "tonne-years held on it, median; CCS gap: median levelised cost minus conventional (NOK/kg); cheapest: "
          "share of sites where conventional / submerged / closed production is cheapest (%); companies, cut capacity "
          "and closed units: all licence holders in the area with cut capacity (register, December 2026), and the "
          "closed units it carries at the unit's median standing biomass.",
          "lcccccccccc",
          [r" & & & & \multicolumn{2}{c}{CCS gap} & \multicolumn{2}{c}{Cheapest (\%)} & \multicolumn{3}{c}{Cut capacity in the area} \\",
           r"Area & Sites & $K$ (t) & On $K$ (\%) & Base & Scenario & Base & Scenario & Companies & Tonnes & Closed units \\"],
          body)


def main(workers):
    cycles = [c for c in complete_cycles() if c["production_area_code"] in AREAS]
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(reprice, cycles), ignore_index=True)
    data.to_csv(RUNS / "red_area.csv", index=False)
    areas, cap = by_area(data), capacity(data)
    areas.to_csv(OUT / "red_area_by_area.csv", index=False)
    cap.to_csv(OUT / "red_area_capacity.csv", index=False)
    table(areas, cap, OUT / "tables/red_area.tex")
    print(areas.to_string(index=False))
    print(cap.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Red-area scenario: holder cut capacity in the closed unit.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
