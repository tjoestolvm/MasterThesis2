"""The unit of analysis: one row per production cycle, then one row per site (mean over its cycles).

A site keeps its production system for many cycles, so the thesis compares systems per site. A cycle
is included only when every strategy reached harvest (matched comparison). Every "gap" is the
alternative's value minus the conventional value in the same cycle; a site's gap is the mean over its
cycles, so every site has the same weight whether it has one cycle or four.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from economics.parameters import load_parameters, value
from .style import ALTERNATIVES

SINGLE = ["submerged", "semi_closed"]  # one system for the whole cycle: the choice conventional / Sub / SC
STRATEGIES = ["conventional", *ALTERNATIVES]
ITEMS = ["feed", "smolts", "treatments", "labour", "infrastructure_capital", "infrastructure_operation",
         "licence", "well_boat", "lice_prevention"]
PRICES = value(load_parameters(Path(__file__).resolve().parents[2] / "config/economics/shared.json"),
               "price_scenarios_nok_per_kg_round")
WEEKS_PER_YEAR = 52


def sweep_reach(breakeven_runs):
    """(lowest, highest) realised treatment weeks per year of the conventional cohort at the top of the
    break-even sweep (run_breakeven.py)."""
    conv = breakeven_runs[breakeven_runs.scenario_id.eq("conventional")]
    top = conv.loc[conv.burden.eq(conv.burden.max()), "treatment_weeks_per_year"]
    return top.min(), top.max()


def load_summary(runs, complete_keys):
    """summary.csv restricted to the complete cycles."""
    s = pd.read_csv(runs / "summary.csv", parse_dates=["stocked"])
    return s[s.key.isin(complete_keys)].copy()


def _wide(summary, column):
    return summary.pivot_table(index="key", columns="scenario_id", values=column)


def gaps(summary, column="lcop_nok_per_kg_round", alternatives=ALTERNATIVES):
    """Per cycle (key): each alternative's value minus conventional."""
    wide = _wide(summary, column)
    return wide[alternatives].sub(wide["conventional"], axis=0)


def cycle_results(summary):
    """One row per cycle: site conditions under conventional production, gaps and levels by strategy."""
    summary = summary.assign(mortality_percent=summary.background_deaths_percent + summary.treatment_deaths_percent)
    conv = summary[summary.scenario_id.eq("conventional")].set_index("key")
    sub = summary[summary.scenario_id.eq("submerged")].set_index("key")
    out = pd.DataFrame({
        "locality_id": conv.locality_id, "locality_name": conv.locality_name,
        "production_area": conv.production_area_code, "stocked": conv.stocked,
        "site_cages_source": conv.site_cages_source,
        "temperature_c": conv.mean_temperature_c,
        # treatment burden: weeks with a reported treatment per 52 weeks of the conventional cycle,
        # the basis of the break-even and national burdens
        "treatment_weeks_per_year": conv.treatment_weeks / (conv.days_to_harvest / 7) * WEEKS_PER_YEAR,
        "lice_exposure_ratio": sub.lice_exposure_ratio,  # R: copepodids at 15-19 m relative to 1-15 m
        "lcop_conventional": conv.lcop_nok_per_kg_round,
        "days_to_harvest_conventional": conv.days_to_harvest,
        "treatment_weeks_conventional": conv.treatment_weeks,
        "mortality_conventional": conv.mortality_percent,
        "round_t_per_year_conventional": conv.round_t_per_year,
    })
    for column, name in (("lcop_nok_per_kg_round", "gap"), ("treatment_weeks", "diff_treatment_weeks"),
                         ("days_to_harvest", "diff_days"), ("mortality_percent", "diff_mortality"),
                         ("round_t_per_year", "diff_round_t_per_year")):
        out = out.join(gaps(summary, column).add_prefix(f"{name}_"))
    for item in ITEMS:
        out = out.join(gaps(summary, f"lcop_{item}").add_prefix(f"gap_{item}_"))
    for price in PRICES:
        out = out.join(_wide(summary, f"eav_mnok_per_year_at_{price}")[STRATEGIES].add_prefix(f"eav{price}_"))
    return out


def cheapest(frame, alternatives=SINGLE, prefix="gap_"):
    """The cheapest strategy per row among conventional and the given alternatives."""
    table = frame[[f"{prefix}{a}" for a in alternatives]].rename(columns=lambda c: c[len(prefix):])
    return table.assign(conventional=0.0).idxmin(axis=1)


def site_breakeven(breakeven, keys):
    """Per site and alternative: the median break-even burden over its uncensored cycles (inf = none
    within the sweep), and the mean cost gap without treatments."""
    b = breakeven[breakeven.key.isin(keys) & breakeven.censored_from.isna()].copy()
    b["burden"] = b.breakeven_weeks_per_year.fillna(np.inf)
    by = b.groupby(["locality_id", "scenario_id"])
    return (by.burden.median().unstack().add_prefix("breakeven_")
            .join(by.gap_at_0.mean().unstack().add_prefix("gap_at_zero_burden_")))


def site_results(cycles, breakeven, positions, predictions):
    """One row per site: means over its cycles, position, break-even, Chapter 5 prediction and the
    cheapest system (of conventional, submerged and semi-closed, and of all seven strategies)."""
    numeric = cycles.select_dtypes("number").columns.difference(["locality_id", "production_area"])
    by = cycles.groupby("locality_id")
    site = pd.concat([by[["locality_name", "production_area", "site_cages_source"]].first(),
                      by.size().rename("cycles"), by[numeric].mean(), positions, predictions,
                      site_breakeven(breakeven, cycles.index)], axis=1)
    site = site.loc[by.size().index].copy()  # sites of the compared cycles only (positions and predictions cover more)
    site["production_area"] = site.production_area.astype(int)
    site["cheapest"] = cheapest(site)
    site["cheapest_of_all"] = cheapest(site, ALTERNATIVES)
    # Does the cheapest of the three change between the site's cycles? (NaN for single-cycle sites)
    per_cycle = cheapest(cycles).groupby(cycles.locality_id).nunique()
    site["cheapest_changes"] = per_cycle.gt(1).where(site.cycles > 1)
    return site


def winner_stability(cycles, alternatives=SINGLE):
    """One row per pair of consecutive cycles at the same site (ordered by stocking): the cheapest system in
    each, and what it costs in the later cycle (NOK/kg round weight above that cycle's cheapest) to use
      cost_previous      the system that was cheapest in the earlier cycle (choosing from one cycle),
      cost_fixed         the site's cheapest system over all its cycles (one system kept; chosen in hindsight),
      cost_conventional  conventional production."""
    c = cycles.sort_values(["locality_id", "stocked"])
    g = c[[f"gap_{a}" for a in alternatives]].rename(columns=lambda x: x[len("gap_"):]).assign(conventional=0.0)
    winner = g.idxmin(axis=1)
    fixed = g.groupby(c.locality_id).transform("mean").idxmin(axis=1)
    following = pd.Series(c.index, index=c.index).groupby(c.locality_id).shift(-1).dropna()
    later = g.loc[following.to_numpy()]
    best = later.min(axis=1).to_numpy()
    def cost(choice):
        return later.to_numpy()[np.arange(len(later)), [g.columns.get_loc(x) for x in choice]] - best
    out = pd.DataFrame({"locality_id": c.locality_id.loc[following.index].to_numpy(),
                        "production_area": c.production_area.loc[following.index].astype(int).to_numpy(),
                        "key": following.index, "next_key": following.to_numpy(),
                        "winner": winner.loc[following.index].to_numpy(), "next_winner": winner.loc[later.index].to_numpy(),
                        "cost_previous": cost(winner.loc[following.index]), "cost_fixed": cost(fixed.loc[following.index]),
                        "cost_conventional": cost(["conventional"] * len(later))})
    out["changed"] = out.winner.ne(out.next_winner)
    return out


def national_burden(site_year, from_year=2024, min_weeks=26):
    """Treatment weeks per year at conventional sites nationally (site-years with fish at least half the year)."""
    recent = site_year[site_year.conventional & site_year.year.ge(from_year) & site_year.weeks_with_fish.ge(min_weeks)]
    return recent.treat_weeks / recent.weeks_with_fish * WEEKS_PER_YEAR


def temperature_at(burden, parameters):
    """Temperature of a typical Chapter 5 site whose expected burden is `burden` (other characteristics at the median)."""
    p = parameters.iloc[0]
    return p.typical_temp + np.log(burden / p.typical_burden) / p.beta_temp


def site_ranking(site, price=80):
    """Sites ranked by result per kg round weight at `price` with their cheapest strategy (of all seven),
    with the result under conventional production for comparison."""
    lcop = pd.DataFrame({"conventional": site.lcop_conventional,
                         **{a: site.lcop_conventional + site[f"gap_{a}"] for a in ALTERNATIVES}})
    out = pd.DataFrame({"locality_name": site.locality_name, "production_area": site.production_area,
                        "cycles": site.cycles, "best_strategy": lcop.idxmin(axis=1),
                        "lcop_best": lcop.min(axis=1), "lcop_conventional": site.lcop_conventional})
    out["result_best"] = price - out.lcop_best
    out["result_conventional"] = price - out.lcop_conventional
    out = out.sort_values("result_best", ascending=False)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out


def switching_gain(site):
    """Sites ranked by what they gain per kg by replacing conventional production with their best
    alternative (lowest cost of the six alternatives); negative = conventional is cheaper by that much."""
    lcop = pd.DataFrame({a: site.lcop_conventional + site[f"gap_{a}"] for a in ALTERNATIVES})
    out = pd.DataFrame({"locality_name": site.locality_name, "production_area": site.production_area,
                        "cycles": site.cycles, "best_alternative": lcop.idxmin(axis=1),
                        "lcop_conventional": site.lcop_conventional, "lcop_best_alternative": lcop.min(axis=1)})
    out["gain_nok_per_kg"] = out.lcop_conventional - out.lcop_best_alternative
    out = out.sort_values("gain_nok_per_kg", ascending=False)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out
