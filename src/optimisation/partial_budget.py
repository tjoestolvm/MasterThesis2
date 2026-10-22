"""Stochastic partial budget of each strategy against open net pens (user decisions 2026-10-22).

The method follows Walde et al. (2023, Prev. Vet. Med. 221, 106062): only the items that
differ between a change and the baseline enter, and uncertain inputs are drawn by Monte
Carlo, so the result is a distribution of the net benefit of the change. Here the change is
a strategy, the baseline open net pens (conventional_matched) at the same site and cycle.

Biology is held at the simulated values (harvested kilos, growth, mortality, treatments);
only costs are uncertain. Each cost factor (economics.skeleton.FACTORS) gets a multiplier
drawn from a symmetric triangular distribution around 1 with its own half-width
(config/optimisation.json, "partial_budget": +-20 % for Fiskeridirektoratet data, +-50 % for
capex and assumptions); a uniform distribution with the same bounds is the sensitivity.
Every strategy and the baseline use the same draws, so uncertainty in shared items cancels.

Unit: EAV, MNOK per year. Every item is annualised over its own rule's cycle, so the items
add up exactly to the EAV difference:
    dEAV = p (kg_s a_s - kg_0 a_0) - sum_g  f_g (PV_s,g a_s - PV_0,g a_0)
with a the annuity factor for the cycle and f_g the product of group g's factors.
The rule of each strategy is the EAV-optimal rule at base costs (chosen before costs are
known); "reoptimised" (the best rule for each draw) is reported as a sensitivity.
"""
import numpy as np

from economics.skeleton import FACTORS, GROUPS
from optimisation.cost_uncertainty import annuity_factor, quantiles

DISTRIBUTIONS = ("triangular", "uniform")


def check_settings(s):
    """Reject settings that could give impossible (zero or negative) costs."""
    ranges = s["ranges"]
    if set(ranges) != set(FACTORS):
        raise ValueError(f"partial_budget.ranges needs exactly the factors {FACTORS}")
    for f, h in ranges.items():
        if not 0 <= float(h) < 1:
            raise ValueError(f"Half-width for {f} must be in [0, 1), got {h}")
    for k in ("distribution", "sensitivity_distribution"):
        if s[k] not in DISTRIBUTIONS:
            raise ValueError(f"{k} must be one of {DISTRIBUTIONS}")
    if int(s["draws"]) < 2:
        raise ValueError("draws must be at least 2")


def draw_factors(s, distribution):
    """draws x factors matrix of multipliers in [1 - h, 1 + h], symmetric around 1.

    The same uniform numbers (same seed) are transformed for both distributions, so the
    triangular and the uniform run differ only in the distribution."""
    rng = np.random.default_rng(int(s["seed"]))
    u = rng.random((int(s["draws"]), len(FACTORS)))
    h = np.array([float(s["ranges"][f]) for f in FACTORS])
    if distribution == "uniform":
        x = 2 * u - 1
    else:  # inverse CDF of the symmetric triangular distribution on [-1, 1], mode 0
        x = np.where(u < 0.5, np.sqrt(2 * u) - 1, 1 - np.sqrt(2 * (1 - u)))
    m = 1 + h * x
    assert (m > 0).all(), "non-positive cost multiplier"
    return m


def group_scale(m):
    """draws x groups: each cost group scales with the product of its factors."""
    index = {f: i for i, f in enumerate(FACTORS)}
    return np.column_stack([np.prod(m[:, [index[f] for f in GROUPS[g][1]]], axis=1) for g in GROUPS])


def tornado(y, m):
    """Standardised regression coefficients of y on the factors (Walde et al. 2023, Fig. 3)."""
    sd_y = y.std()
    if sd_y == 0:
        return [], 1.0
    use = [i for i in range(m.shape[1]) if m[:, i].std() > 0]
    X = np.column_stack([np.ones(len(y)), m[:, use]])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    fit = X @ beta
    r2 = 1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    coef = [dict(factor=FACTORS[i], coef=round(float(b * m[:, i].std() / sd_y), 4)) for i, b in zip(use, beta[1:])]
    return sorted(coef, key=lambda c: -abs(c["coef"])), round(float(r2), 4)


def run(grid, prices, r, s, base_optimum):
    """Partial budget per price and strategy against the baseline strategy.

    grid: one row per rule with key, strategy, admissible, pv_gutted_kg, cycle_weeks,
    gutted_kg, production_weeks and pvg_<group>; base_optimum: {strategy: {price: key}}.
    """
    check_settings(s)
    base = s["baseline"]
    groups = list(GROUPS)
    categories = list(dict.fromkeys(GROUPS[g][0] for g in groups))
    in_cat = {c: [j for j, g in enumerate(groups) if GROUPS[g][0] == c] for c in categories}
    pv = grid[[f"pvg_{g}" for g in groups]].fillna(0.0).to_numpy(float)
    if (pv < 0).any():
        raise ValueError("A cost group has negative present value")
    a = annuity_factor(r, grid.cycle_weeks.to_numpy(float)) / 1e6       # MNOK/year per NOK of cycle NPV
    annual = pv * a[:, None]                                            # rules x groups, MNOK/year
    kg = grid.pv_gutted_kg.to_numpy(float)
    ok = grid.admissible.to_numpy(bool)
    keys = grid.key.to_numpy()
    row = {k: i for i, k in enumerate(keys)}
    strategies = list(dict.fromkeys(grid.strategy))
    cols = {sid: np.flatnonzero(grid.strategy.to_numpy() == sid) for sid in strategies}
    main, sens = s["distribution"], s["sensitivity_distribution"]
    m = {d: draw_factors(s, d) for d in {main, sens}}
    scale = {d: group_scale(x) for d, x in m.items()}
    cost_draws = scale[main] @ annual.T                                 # draws x rules, MNOK/year
    info = lambda i: dict(rule=str(keys[i]), cycle_weeks=int(grid.cycle_weeks.iloc[i]),
                          production_weeks=int(grid.production_weeks.iloc[i]),
                          gutted_t=round(float(grid.gutted_kg.iloc[i]) / 1000, 1))
    summary = {}
    for p in prices:
        k0 = base_optimum[base][str(p)]
        if k0 is None:
            summary[str(p)] = None
            continue
        i0 = row[k0]
        eav = p * kg * a - cost_draws
        eav[:, ~ok] = -np.inf
        best = {sid: eav[:, c].max(axis=1) for sid, c in cols.items() if ok[c].any()}
        out = {}
        for sid in strategies:
            if sid == base:
                continue
            k = base_optimum[sid][str(p)]
            if k is None or base not in best:
                out[sid] = None
                continue
            i = row[k]
            diff = annual[i] - annual[i0]                               # extra cost per group, MNOK/year
            revenue = p * (kg[i] * a[i] - kg[i0] * a[i0])
            d_main = revenue - scale[main] @ diff
            d_sens = revenue - scale[sens] @ diff
            items = {c: dict(base=round(float(-diff[j].sum()), 3), **quantiles(-(scale[main][:, j] @ diff[j])))
                     for c, j in in_cat.items()}
            coef, r2 = tornado(d_main, m[main])
            base_value = revenue - diff.sum()
            # Break-even multiplier of each factor, others at 1: dEAV is linear in a single factor.
            breakeven = {}
            for f in FACTORS:
                slope = -sum(diff[j] for j, g in enumerate(groups) if f in GROUPS[g][1])
                if abs(slope) > 1e-9:
                    breakeven[f] = round(float(1 - base_value / slope), 4)
            reopt = best[sid] - best[base]
            out[sid] = dict(**info(i), baseline=info(i0), revenue=round(float(revenue), 3), items=items,
                            base=round(float(base_value), 3), deav=quantiles(d_main),
                            p_better=round(float((d_main > 0).mean()), 4),
                            sensitivity=dict(deav=quantiles(d_sens), p_better=round(float((d_sens > 0).mean()), 4)),
                            reoptimised=dict(deav=quantiles(reopt), p_better=round(float((reopt > 0).mean()), 4)),
                            tornado=coef, r2=r2, breakeven=breakeven)
        summary[str(p)] = out
    return dict(settings=s, factors=list(FACTORS), baseline=base, categories=categories, summary=summary)
