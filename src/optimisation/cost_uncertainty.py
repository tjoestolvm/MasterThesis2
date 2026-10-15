"""Monte Carlo over cost uncertainty on an already simulated rule grid.

Every cost factor (feed, smolts, treatments, ..., capex per technology; see
economics.skeleton.FACTORS) gets its own multiplier, drawn independently within
[low, high] around 1 (user decision 2026-10-15: up to and including +-50 %). A cost group's
present value scales with the product of its factors (maintenance with both the
technology's capex and maintenance-and-energy), so no rule is simulated again. Biology,
harvested kilos, the salmon price, the discount rate and economic lives are held at base.

Two views per strategy and price:
  fixed      the rule that is optimal at base costs, kept whatever the costs turn out
             to be (the rule is chosen before costs are known): its EAV distribution;
  reoptimised the best rule for each draw (costs known in advance): its EAV
             distribution, how often each rule is optimal, and which strategy wins.
"""
import numpy as np

from economics.skeleton import FACTORS, GROUPS

DISTRIBUTIONS = ("uniform", "triangular")
QUANTILES = (5, 25, 50, 75, 95)


def check_settings(s):
    """Reject settings that could produce impossible (negative) costs."""
    low, high = float(s["low"]), float(s["high"])
    if not 0 <= low <= 1 <= high:
        raise ValueError(f"Cost multipliers need 0 <= low <= 1 <= high, got low={low}, high={high}")
    if s["distribution"] not in DISTRIBUTIONS:
        raise ValueError(f"distribution must be one of {DISTRIBUTIONS}")
    if int(s["draws"]) < 1:
        raise ValueError("draws must be positive")
    return low, high


def draw_multipliers(s):
    """draws x factors matrix of cost multipliers within [low, high]."""
    low, high = check_settings(s)
    rng = np.random.default_rng(int(s["seed"]))
    shape = (int(s["draws"]), len(FACTORS))
    if s["distribution"] == "uniform":
        m = rng.uniform(low, high, shape)
    else:
        m = rng.triangular(low, 1.0, high, shape)
    assert (m >= 0).all(), "negative cost multiplier"
    return m


def annuity_factor(r, weeks):
    """EAV per NOK of cycle NPV (metrics.equivalent_annual is linear in the NPV)."""
    years = np.asarray(weeks, dtype=float) / 52.0
    return 1 / years if r == 0 else r / (1.0 - (1.0 + r) ** -years)


def quantiles(x):
    q = np.percentile(x, QUANTILES)
    return {f"p{k}": round(float(v), 3) for k, v in zip(QUANTILES, q)} | {"mean": round(float(x.mean()), 3)}


def run(grid, prices, r, settings, base_optimum):
    """Summary per price and strategy, plus the draws at every price for audit.

    grid: one row per rule with admissible, pv_gutted_kg, cycle_weeks and pvg_<group>.
    base_optimum: {strategy: {price: key}} at base costs (policy_grid.optima).
    """
    m = draw_multipliers(settings)
    pv = grid[[f"pvg_{g}" for g in GROUPS]].fillna(0.0).to_numpy(float)
    if (pv < 0).any():
        raise ValueError("A cost group has negative present value; multipliers would not bound it")
    index = {f: i for i, f in enumerate(FACTORS)}
    scale = np.column_stack([np.prod(m[:, [index[f] for f in GROUPS[g][1]]], axis=1) for g in GROUPS])
    costs = scale @ pv.T                               # draws x rules, never negative
    a = annuity_factor(r, grid.cycle_weeks.to_numpy(float))
    ok = grid.admissible.to_numpy(bool)
    keys = grid.key.to_numpy()
    strategies = list(dict.fromkeys(grid.strategy))
    columns = {sid: np.flatnonzero(grid.strategy.to_numpy() == sid) for sid in strategies}
    summary, draws = {}, {}
    for p in prices:
        eav = (p * grid.pv_gutted_kg.to_numpy(float) - costs) * a / 1e6
        eav[:, ~ok] = -np.inf
        best_eav, fixed_eav, out = {}, {}, {}
        for sid in strategies:
            cols = columns[sid]
            k0 = base_optimum[sid][str(p)]
            if k0 is None or not ok[cols].any():
                out[sid] = None
                continue
            fixed = eav[:, int(np.flatnonzero(keys == k0)[0])]
            pick = cols[np.argmax(eav[:, cols], axis=1)]
            reopt = eav[np.arange(len(m)), pick]
            best_eav[sid], fixed_eav[sid] = reopt, fixed
            chosen, counts = np.unique(keys[pick], return_counts=True)
            top = np.argsort(-counts)[:5]
            out[sid] = dict(base_rule=k0, fixed=quantiles(fixed), reoptimised=quantiles(reopt),
                            p_loss_fixed=round(float((fixed < 0).mean()), 4),
                            p_loss_reoptimised=round(float((reopt < 0).mean()), 4),
                            p_base_rule_optimal=round(float((keys[pick] == k0).mean()), 4),
                            optimal_rules=[dict(key=str(chosen[i]), share=round(float(counts[i] / len(m)), 4)) for i in top])
        ids = list(best_eav)
        if ids:
            winner = np.argmax(np.column_stack([best_eav[s] for s in ids]), axis=1)
            for i, sid in enumerate(ids):
                out[sid]["p_best_strategy"] = round(float((winner == i).mean()), 4)
        summary[str(p)] = out
        draws[str(p)] = {sid: dict(fixed=fixed_eav[sid], reoptimised=best_eav[sid]) for sid in ids}
    return dict(settings=settings, factors=list(FACTORS), summary=summary), m, draws
