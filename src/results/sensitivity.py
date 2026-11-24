"""Site-level sensitivity results: tornado, switching values, scenarios by region and the
investment x treatment-burden map.

Every value is per site, as in sites.py: a site's cost gap is the mean over its compared cycles.
A linear factor's switching value is solved from the site's mean gap and mean slope (exact, since
the mean of linear functions is linear); the discount rate's switching value is the median over the
site's cycles (inf: no switching value).
"""
import math
import numpy as np
import pandas as pd
from economics.parameters import value
from economics.sensitivity import linear_switch, multiplier
from .style import ALTERNATIVES
from .sites import STRATEGIES

MAP_FACTOR = "sc_investment"
MAP_MULTIPLIERS = np.round(np.arange(0.25, 1.501, 0.05), 2)
MAP_BURDENS = np.arange(0, 20.01, 1.0)  # realised treatment weeks per year with fish
SC_STRATEGIES = [s for s in ALTERNATIVES if s != "submerged"]


def _sites(frame, cycles):
    return frame.index.get_level_values("key").map(cycles.locality_id)


def site_gaps(runs, cycles):
    """Per case and site: each alternative's mean cost gap to conventional (NOK/kg round) over the site's cycles."""
    d = runs[runs.key.isin(cycles.index)]
    wide = d.pivot_table(index=["case_id", "key"], columns="scenario_id", values="lcop_nok_per_kg_round")
    gaps = wide[ALTERNATIVES].sub(wide.conventional, axis=0)
    return (gaps.groupby([gaps.index.get_level_values("case_id"), _sites(gaps, cycles)]).mean()
            .rename_axis(["case_id", "locality_id"]))


def site_cheapest(gaps):
    """Per case and site: the cheapest of all seven strategies."""
    return gaps.assign(conventional=0.0)[STRATEGIES].idxmin(axis=1)


def levels(factor, params):
    """(low, high) multipliers of a factor; a missing level is the base (1)."""
    return tuple(multiplier(params, factor, lv) if lv in factor else 1.0 for lv in ("low", "high"))


def tornado(gaps, spec):
    """Median site gap per factor and alternative at the base, low and high level (base where a level is missing)."""
    median = gaps.groupby(level="case_id").median()
    rows = []
    for f in spec["factors"]:
        for sid in ALTERNATIVES:
            base = median.loc["base", sid]
            low = median.loc[f"{f['id']}_low", sid] if "low" in f else base
            high = median.loc[f"{f['id']}_high", sid] if "high" in f else base
            rows.append(dict(factor=f["id"], scenario_id=sid, base=base, low=low, high=high))
    return pd.DataFrame(rows)


def site_switching(switching, cycles, spec, params):
    """Per site, factor and alternative: mean base gap, switching multiplier and switching value."""
    d = switching[switching.key.isin(cycles.index)].assign(locality_id=lambda x: x.key.map(cycles.locality_id))
    out = []
    for f in spec["factors"]:
        reference = value(params, f["reference"])
        g = d[d.factor.eq(f["id"])].groupby(["locality_id", "scenario_id"])
        if f.get("switching", "linear") == "linear":
            s = g[["gap_base", "slope_nok_per_kg"]].mean()
            k = [linear_switch(a, b) for a, b in zip(s.gap_base, s.slope_nok_per_kg)]
            s = s.assign(switching_multiplier=k)
        else:
            s = g.agg(gap_base=("gap_base", "mean"), slope_nok_per_kg=("slope_nok_per_kg", "mean"),
                      switching_multiplier=("switching_multiplier", "median"))
        out.append(s.assign(factor=f["id"], switching_value=s.switching_multiplier * reference).reset_index())
    return pd.concat(out, ignore_index=True)


def switching_summary(site_sw, spec, params):
    """Per factor and alternative it affects: share of sites where the alternative is dearer at the base,
    the switching value those sites need (median and quartiles, as multiplier) and the share of all
    sites whose ranking against conventional changes within the factor's low-high range."""
    rows = []
    for f in spec["factors"]:
        lo, hi = sorted(levels(f, params))
        for sid in ALTERNATIVES:
            d = site_sw[site_sw.factor.eq(f["id"]) & site_sw.scenario_id.eq(sid)]
            if d.empty or (f.get("switching", "linear") == "linear" and d.slope_nok_per_kg.abs().max() < 1e-9):
                continue  # the factor does not affect this alternative's gap
            dearer = d[d.gap_base > 0]
            k = dearer.switching_multiplier
            rows.append(dict(factor=f["id"], scenario_id=sid, sites=len(d), dearer_share=len(dearer) / len(d),
                             needed_median=k.median() if len(k) else math.nan,
                             needed_q25=k.quantile(.25, interpolation="nearest") if len(k) else math.nan,
                             needed_q75=k.quantile(.75, interpolation="nearest") if len(k) else math.nan,
                             never_share=np.isinf(k).mean() if len(k) else math.nan,
                             flips_in_range=d.switching_multiplier.between(lo, hi).mean()))
    return pd.DataFrame(rows)


def investment_burden_map(breakeven_runs, switching, base_runs, cycles, multipliers=MAP_MULTIPLIERS):
    """Share of sites where each semi-closed strategy is cheaper than conventional, by treatment burden
    (synthetic schedules, run_breakeven.py) and semi-closed investment multiplier.

    The investment enters linearly: LCOP(n, m) = LCOP(n) + (m - 1) PV_inv / PV_kg(n), where PV_inv is the
    present value of the costs that scale with the semi-closed investment (capital and maintenance; the
    slope of the gap in run_sensitivity.py times the base PV of output). PV_inv does not depend on the
    burden, because the semi-closed unit keeps no treatments and so its occupancy is the same in every run.
    The burden is the conventional cohort's realised treatment weeks per year with fish; each cycle's gap
    is interpolated onto MAP_BURDENS, which every cycle's sweep reaches (at least 20.7 weeks per year).
    """
    sw = switching[switching.factor.eq(MAP_FACTOR) & switching.key.isin(cycles.index)].set_index(["key", "scenario_id"])
    base = base_runs[base_runs.case_id.eq("base")].set_index(["key", "scenario_id"]).pv_round_kg
    pv_inv = (sw.slope_nok_per_kg * base.reindex(sw.index)).rename("pv_inv")
    b = breakeven_runs[breakeven_runs.key.isin(cycles.index)]
    conv = b[b.scenario_id.eq("conventional")].set_index(["key", "burden"])
    rows = []
    for sid in SC_STRATEGIES:
        a = b[b.scenario_id.eq(sid)].set_index(["key", "burden"])
        ok = a.policy_status.eq("harvested") & conv.policy_status.reindex(a.index).eq("harvested")
        a = a[ok]
        inv = pv_inv.xs(sid, level="scenario_id").reindex(a.index.get_level_values("key")).to_numpy()
        conv_lcop = conv.lcop_nok_per_kg_round.reindex(a.index).to_numpy()
        site = a.index.get_level_values("key").map(cycles.locality_id)
        # The gap is linear in m, so its two parts are interpolated onto the burden grid once per cycle.
        frame = pd.DataFrame(dict(key=a.index.get_level_values("key"), site=site,
                                  rate=a.treatment_weeks_per_year.to_numpy(),
                                  gap=a.lcop_nok_per_kg_round.to_numpy() - conv_lcop,
                                  per_m=inv / a.pv_round_kg.to_numpy()))
        on_grid = []
        for (key, s), c in frame.groupby(["key", "site"], sort=False):
            c = c.sort_values("rate")
            inside = MAP_BURDENS[MAP_BURDENS <= c.rate.max()]
            on_grid.append(pd.DataFrame(dict(site=s, burden=inside, gap=np.interp(inside, c.rate, c.gap),
                                             per_m=np.interp(inside, c.rate, c.per_m))))
        on_grid = pd.concat(on_grid, ignore_index=True)
        for m in multipliers:
            g = (on_grid.gap + (m - 1) * on_grid.per_m).groupby([on_grid.site, on_grid.burden]).mean()
            by = g.groupby(level=1)
            rows += [dict(scenario_id=sid, burden=n, multiplier=m, sites=len(v), share_cheaper=(v < 0).mean(),
                          median_gap=v.median()) for n, v in by]
    return pd.DataFrame(rows)
