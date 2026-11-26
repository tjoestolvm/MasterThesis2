"""Decision rules: choosing conventional, submerged or semi-closed at a site from what is known about it.

Each rule picks one system per site; it is scored against the site's cheapest system in the model
(hindsight) by the share of sites picked right and by the mean saving per kg relative to always
choosing conventional. Rules with tuned thresholds are evaluated out of sample: the thresholds are
chosen on the sites of the other production areas (leave-one-area-out).
"""
import numpy as np
import pandas as pd
from .sites import SINGLE

GRID = np.arange(0, 20.5, 0.5)  # candidate thresholds, treatment weeks per year


def threshold_rule(x, submerged_above, semi_closed_above):
    """Semi-closed above the higher threshold, submerged above the lower one, else conventional."""
    choice = np.where(x > semi_closed_above, "semi_closed", np.where(x > submerged_above, "submerged", "conventional"))
    return pd.Series(choice, index=x.index)


def cost_of(choice, site):
    """Cost gap to conventional of the chosen system at each site (0 for conventional)."""
    gap = pd.concat([site[f"gap_{a}"] for a in SINGLE] + [pd.Series(0.0, index=site.index, name="gap_conventional")], axis=1)
    gap.columns = [*SINGLE, "conventional"]
    return pd.Series(gap.to_numpy()[np.arange(len(site)), gap.columns.get_indexer(choice)], index=site.index)


def best_thresholds(x, site):
    """Thresholds with the lowest mean cost on these sites (sub <= semi-closed threshold)."""
    best = None
    for t_sub in GRID:
        for t_sc in GRID[GRID >= t_sub]:
            cost = cost_of(threshold_rule(x, t_sub, t_sc), site).mean()
            if best is None or cost < best[0]:
                best = (cost, t_sub, t_sc)
    return best[1], best[2]


def tuned_rule(x, site):
    """Threshold rule on x, thresholds tuned on the other production areas (leave-one-area-out)."""
    choice = pd.Series("conventional", index=site.index, dtype=object)
    for area in site.production_area.unique():
        test, train = site.production_area.eq(area), site.production_area.ne(area)
        t_sub, t_sc = best_thresholds(x[train], site[train])
        choice[test] = threshold_rule(x[test], t_sub, t_sc)
    return choice


def area_majority(site):
    """The cheapest system at most of the other sites in the same production area (leave-one-site-out)."""
    counts = pd.crosstab(site.production_area, site.cheapest)
    choice = {}
    for sid, row in site.iterrows():
        others = counts.loc[row.production_area].copy()
        others[row.cheapest] -= 1
        choice[sid] = others.idxmax()
    return pd.Series(choice)


def evaluate(site, rules):
    """Score each rule over the sites it picks for (n): share picked right, mean saving (NOK/kg) against
    always conventional and the share choosing each system. A site without a pick is left out."""
    rows = []
    for name, choice in rules.items():
        choice = choice.reindex(site.index).dropna()
        scored = site.loc[choice.index]
        rows.append(dict(rule=name, n=len(choice), right=(choice == scored.cheapest).mean(),
                         saving=-cost_of(choice, scored).mean(),
                         **{f"share_{s}": choice.eq(s).mean() for s in ["conventional", *SINGLE]}))
    return pd.DataFrame(rows).set_index("rule")


def rules(site, breakeven_thresholds):
    """The rules reported in the thesis, from least to most informed.

    A site without a Chapter 5 prediction is left out of the predicted-burden rules (no pick)."""
    predicted, burden = site.predicted_treatment_weeks_per_year.dropna(), site.treatment_weeks_per_year
    t_sub, t_sc = breakeven_thresholds["submerged"], breakeven_thresholds["semi_closed"]
    return {
        "Always conventional": pd.Series("conventional", index=site.index),
        "Majority of the other sites in the production area": area_majority(site),
        "Predicted burden (Chapter 5) against the break-even burdens": threshold_rule(predicted, t_sub, t_sc),
        "Predicted burden, thresholds tuned on the other areas": tuned_rule(predicted, site.loc[predicted.index]),
        "Reported burden against the break-even burdens": threshold_rule(burden, t_sub, t_sc),
        "Reported burden, thresholds tuned on the other areas": tuned_rule(burden, site),
        "Cheapest system in the model (hindsight)": site.cheapest,
    }
