"""Simulated lice-treatment weeks for one site, from the fase 1 weekly model.

Every future week gets the linear predictor of the fase 1 model (outputs/weekly_lice/
model.json) for this site: production area, season, the week's lice limit (the site's
own calendar from BarentsWatch), the simulated sea temperature (mean of the previous
weeks near the surface), weeks since stocking and the site's stage 1 environment, with
the year effect averaged over 2021-2025. The site's own level theta is drawn from its
empirical Bayes posterior, and a cycle level from the cycle distribution, once per
future. Weeks since the last treatment follow the simulated treatments
(weekly.hazard.simulate).

A simulated treatment week takes its records (method, scope, products) from one of the
site's own treatment weeks in 2020-2025 at the same time of year, so methods and
coverage are the site's own practice, and the unchanged biology reads them exactly as
it reads observed treatments.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from weekly import hazard as H
from weekly.panel import RAW, YEARS

FIELDS = ["intervention_count", "intervention_methods", "intervention_products", "intervention_notes",
          "intervention_action_types"]
RECORD_FROM_YEAR = 2020
RECORD_WINDOW_WEEKS = 6
MIN_RECORDS = 5


def iso_week(dates):
    return pd.DatetimeIndex(dates).isocalendar().week.to_numpy().astype(int)


class TreatmentModel:
    def __init__(self, root, site_id, export):
        root = Path(root)
        m = json.loads((root / "outputs/weekly_lice/model.json").read_text(encoding="utf-8"))
        self.model = m
        self.params = pd.Series(m["params"])
        self.lag = int(m["temperature_lag_weeks"])
        s = m["sites"].get(str(site_id))
        if s is None:
            raise ValueError(f"Site {site_id} is not in the fase 1 model")
        self.site = s
        self.theta_shape, self.theta_rate = s["shape"], s["rate"]
        self.cycle_shape = m["cycle_shape"]
        self.po = int(s["po"])
        years = [p for p in self.params.index if p.startswith("år[")]
        # Average year effect over all years (the reference year has effect 0).
        self.year_effect = float(np.mean([0.0] + [self.params[y] for y in years]))
        self.site_terms = self._site_terms(root, site_id)
        self.spring = self._spring_calendar(root, site_id)
        self.records = self._records(export)

    @staticmethod
    def _site_terms(root, site_id):
        from weekly.panel import stage1_site_years
        sy = stage1_site_years(root)
        g = sy.loc[sy.site == site_id]
        return {k: float(g[k].mean()) for k in H.SITE_TERMS}

    def _spring_calendar(self, root, site_id):
        """Week of year -> 1 if the lice limit is 0.2 (spring), from the site's own reports
        (production area majority for weeks the site never reported)."""
        d = pd.concat([pd.read_csv(Path(root) / RAW / f"barentswatch_lice_{y}.csv", low_memory=False,
                                   usecols=["Uke", "Lokalitetsnummer", "Lusegrense uke", "ProduksjonsområdeId"]) for y in YEARS])
        d["limit"] = pd.to_numeric(d["Lusegrense uke"], errors="coerce")
        site = d.loc[d.Lokalitetsnummer.eq(site_id)].groupby("Uke").limit.median()
        area = d.loc[d.ProduksjonsområdeId.eq(self.po)].groupby("Uke").limit.median()
        cal = {w: int((site.get(w, np.nan) if np.isfinite(site.get(w, np.nan)) else area.get(w, 0.5)) < 0.35)
               for w in range(1, 54)}
        return cal

    @staticmethod
    def _records(export):
        x = export.loc[export.intervention_count.gt(0) & export.date.dt.year.ge(RECORD_FROM_YEAR)].copy()
        x["woy"] = iso_week(x.date)
        return x[["date", "woy", *FIELDS]].reset_index(drop=True)

    def base_eta(self, dates, surface_temp_lead):
        """Linear predictor without the weeks-since-treatment terms for every week.
        surface_temp_lead: weekly surface temperature from `lag` weeks before the first
        date, so the lagged mean exists from the first week."""
        n = len(dates)
        temp_lag = np.array([surface_temp_lead[k:k + self.lag].mean() for k in range(n)])
        woy = iso_week(dates)
        p = pd.DataFrame(dict(iso_year=0, production_area_id=self.po, week_of_year=woy,
                              spring_limit=[self.spring.get(w, 0) for w in woy],
                              cycle_week=np.arange(1, n + 1), weeks_since_treatment=np.nan,
                              **{f"temp_lag{self.lag}": temp_lag}, **self.site_terms))
        X = H.design(p, self.model["blocks"], self.lag, [0], [self.po])
        X = X.reindex(columns=self.model["columns"], fill_value=0.0)
        po_col = f"PO[{self.po}]"
        if po_col in X.columns:
            X[po_col] = 1.0
        base, effects = H.split_eta(self.params, X)
        return base + self.year_effect, effects, temp_lag

    def draw_multiplier(self, rng):
        theta = rng.gamma(self.theta_shape, 1 / self.theta_rate)
        cycle = rng.gamma(self.cycle_shape, 1 / self.cycle_shape)
        return theta, cycle

    def simulate(self, base, effects, multiplier, rng):
        return H.simulate(base, effects, np.array([multiplier]), rng)[0]

    def records_for(self, dates, treated, rng):
        """Treatment fields for every week: empty, or one of the site's own treatment weeks
        from the same time of year (within RECORD_WINDOW_WEEKS, widened if too few)."""
        out = {f: [0 if f == "intervention_count" else ""] * len(dates) for f in FIELDS}
        woy = iso_week(dates)
        for k in np.flatnonzero(treated):
            window = RECORD_WINDOW_WEEKS
            while True:
                d = np.abs(self.records.woy.to_numpy() - woy[k])
                pool = np.flatnonzero(np.minimum(d, 53 - d) <= window)
                if len(pool) >= MIN_RECORDS or window >= 26:
                    break
                window *= 2
            row = self.records.iloc[int(rng.choice(pool))]
            for f in FIELDS:
                out[f][k] = row[f] if not (isinstance(row[f], float) and np.isnan(row[f])) else ("" if f != "intervention_count" else 1)
        out["intervention_count"] = [int(v) for v in out["intervention_count"]]
        return out
