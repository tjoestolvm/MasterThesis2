"""Aggregate the futures of run_forward.py for the reports (no simulation here).

For a salmon price p every rule's EAV in every future is the annuity of
p x PV(kg gutted) - PV(costs) over its cycle (as kombo 4). A rule is eligible only if
the cohort is harvested without a capacity breach in every future. The ex-ante rule of
a strategy is the eligible rule with the highest mean EAV over the futures.
"""
import numpy as np

STRATEGIES = ["conventional_matched", "submerged", "semi_closed", "semi_closed_to_open", "semi_closed_to_submerged"]
LABELS = {"conventional_matched": "Åpen merd", "submerged": "Nedsenkbar merd", "semi_closed": "Semi-lukket",
          "semi_closed_to_open": "Semi-lukket → åpen", "semi_closed_to_submerged": "Semi-lukket → nedsenkbar"}
STAGED = {"semi_closed_to_open", "semi_closed_to_submerged"}
COST_LABELS = {"feed": "Fôr", "smolts": "Smolt", "treatments": "Lusebehandling", "harvest": "Slakt og frakt",
               "other_operating": "Annen drift", "labour": "Lønn", "infrastructure_capital": "Kapital (anlegg)",
               "infrastructure_operation": "Vedlikehold og energi", "licence": "Lisens (MTB)", "transfer": "Overføring"}


def annuity(npv, r, weeks):
    years = weeks / 52.0
    return npv / years if r == 0 else npv * r / (1 - (1 + r) ** -years)


class Futures:
    def __init__(self, meta, arrays, r):
        self.meta, self.r = meta, r
        self.m = arrays["metrics"]
        self.mort, self.treat = arrays["mortality"], arrays["treated"]
        self.keys = [x["key"] for x in meta["rules"]]
        self.rule = {x["key"]: x for x in meta["rules"]}
        self.ix = {k: i for i, k in enumerate(meta["metrics"])}
        self.n = self.m.shape[0]
        self.eligible = np.all(self.m[:, :, self.ix["admissible"]] == 1, axis=0)
        self.hist = {k: dict(zip(meta["metrics"], v)) for k, v in meta["historical"]["metrics"].items()}

    def col(self, name, j=None):
        a = self.m[:, :, self.ix[name]]
        return a if j is None else a[:, j]

    def eav(self, price):
        return annuity(price * self.col("pv_kg") - self.col("pv_cost"), self.r, self.col("cycle_weeks")) / 1e6

    def hist_eav(self, price, key):
        h = self.hist[key]
        return annuity(price * h["pv_kg"] - h["pv_cost"], self.r, h["cycle_weeks"]) / 1e6 if h["admissible"] == 1 else None

    def strategy_rules(self, sid):
        return [j for j, k in enumerate(self.keys) if self.rule[k]["strategy"] == sid]

    def best(self, price):
        """{strategy: column index of the ex-ante rule}."""
        e = np.nanmean(self.eav(price), axis=0)
        out = {}
        for sid in STRATEGIES:
            js = [j for j in self.strategy_rules(sid) if self.eligible[j]]
            if js:
                out[sid] = max(js, key=lambda j: e[j])
        return out

    def hist_best(self, price, sid=None):
        """Key of the historical (kombo 4, observed cycle) optimum on this grid."""
        keys = [k for k in self.keys if (sid is None or self.rule[k]["strategy"] == sid) and self.hist[k]["admissible"] == 1]
        return max(keys, key=lambda k: self.hist_eav(price, k)) if keys else None


def q(x, p):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, p)) if len(x) else None


def stats(x):
    x = np.asarray(x, float)
    return dict(mean=float(np.nanmean(x)), p10=q(x, 10), p90=q(x, 90))


def rule_summary(F, j, price):
    """Distribution over the futures of the metrics compared for one rule."""
    eav = F.eav(price)[:, j]
    pv_cost, pv_kg = F.col("pv_cost", j), F.col("pv_kg", j)
    out = dict(eav=stats(eav), loss=float(np.mean(eav < 0)), lcop=stats(pv_cost / pv_kg),
               npv=stats((price * pv_kg - pv_cost) / 1e6), revenue=stats(price * pv_kg / 1e6), pv_cost=stats(pv_cost / 1e6),
               mortality=stats(100 * F.col("mortality", j)), treatment_mortality=stats(100 * F.col("treatment_mortality", j)),
               treatment_weeks=stats(F.col("treatment_weeks", j)), harvest_weight=stats(F.col("harvest_weight_kg", j)),
               production_weeks=stats(F.col("production_weeks", j)), gutted_t=stats(F.col("gutted_t", j)),
               feed_t=stats(F.col("feed_t", j)),
               costs={c: float(np.nanmean(F.col(f"pv_{c}", j))) / 1e6 for c in COST_LABELS})
    return out


def hist_summary(F, key, price):
    h = F.hist[key]
    if h["admissible"] != 1:
        return None
    return dict(eav=F.hist_eav(price, key), lcop=h["pv_cost"] / h["pv_kg"], npv=(price * h["pv_kg"] - h["pv_cost"]) / 1e6,
                revenue=price * h["pv_kg"] / 1e6, pv_cost=h["pv_cost"] / 1e6, mortality=100 * h["mortality"],
                treatment_mortality=100 * h["treatment_mortality"], treatment_weeks=h["treatment_weeks"],
                harvest_weight=h["harvest_weight_kg"], production_weeks=h["production_weeks"], gutted_t=h["gutted_t"],
                feed_t=h["feed_t"], costs={c: h[f"pv_{c}"] / 1e6 for c in COST_LABELS})


def weekly(F, j):
    """Share of futures (still in production) with a treatment, and cumulative mortality
    (median, 10th and 90th percentile, %) per week."""
    mort = F.mort[:, j, :].astype(float)
    alive = np.isfinite(mort)
    treat = np.where(alive, F.treat[:, j, :], np.nan)
    share = np.nanmean(treat, axis=0)
    n_alive = alive.sum(axis=0)
    keep = n_alive >= max(5, F.n // 2)

    def pct(p):
        return [round(float(np.nanpercentile(mort[:, w], p) * 100), 2) if keep[w] else None for w in range(mort.shape[1])]
    return dict(treated_share=[round(float(s), 4) if keep[w] else None for w, s in enumerate(share)],
                mortality_median=pct(50), mortality_p10=pct(10), mortality_p90=pct(90))


def price_page(F, price):
    best = F.best(price)
    eav = F.eav(price)
    wins = {sid: 0.0 for sid in best}
    for i in range(F.n):
        vals = {sid: eav[i, j] for sid, j in best.items()}
        wins[max(vals, key=vals.get)] += 1 / F.n
    strategies = []
    for sid in STRATEGIES:
        if sid not in best:
            strategies.append(dict(strategy=sid, label=LABELS[sid], missing=True))
            continue
        j = best[sid]
        js = [k for k in F.strategy_rules(sid) if F.eligible[k]]
        vopi = float(np.mean(np.nanmax(eav[:, js], axis=1))) - float(np.mean(eav[:, j]))
        strategies.append(dict(strategy=sid, label=LABELS[sid], key=F.keys[j], rule=F.rule[F.keys[j]],
                               summary=rule_summary(F, j, price), best_share=wins[sid], vopi=vopi))
    mean_eav = np.nanmean(eav, axis=0)
    p10, p90 = np.nanpercentile(eav, 10, axis=0), np.nanpercentile(eav, 90, axis=0)
    heat = {}
    for sid in STAGED:
        cells = [dict(t=F.rule[F.keys[j]]["transfer_g"], h=F.rule[F.keys[j]]["harvest_kg"],
                      v=round(float(mean_eav[j]), 3) if F.eligible[j] else None) for j in F.strategy_rules(sid)]
        heat[sid] = cells
    lines = {}
    for sid in STRATEGIES:
        if sid in STAGED:
            continue
        pts = [(F.rule[F.keys[j]]["harvest_kg"], j) for j in F.strategy_rules(sid)]
        lines[sid] = [dict(h=h, mean=round(float(mean_eav[j]), 3) if F.eligible[j] else None,
                           p10=round(float(p10[j]), 3) if F.eligible[j] else None,
                           p90=round(float(p90[j]), 3) if F.eligible[j] else None) for h, j in sorted(pts)]
    top = max(best, key=lambda s: mean_eav[best[s]])
    return dict(price=price, strategies=strategies, heat=heat, lines=lines, top=top)
