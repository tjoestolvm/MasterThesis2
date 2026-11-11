"""LaTeX tables for the results chapter (bare booktabs tabulars; the suggested caption is a comment on top).

All statistics are across sites unless the table says otherwise. Spread = median [10th, 90th percentile].
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from .style import STRATEGIES as STYLE, ALTERNATIVES
from .sites import SINGLE, ITEMS, PRICES, cheapest, temperature_at
from . import decisions

LABEL = {sid: label.replace("→", r"$\to$") for sid, (label, _, _) in STYLE.items()}
ITEM_LABEL = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "lice_prevention": "Lice prevention",
              "licence": "Licence (MTB)", "well_boat": "Well-boat (split, transfer)", "labour": "Labour",
              "infrastructure_capital": "Capital", "infrastructure_operation": "Maintenance and energy"}
ITEM_GROUPS = {"Operating items": ["feed", "smolts", "treatments", "lice_prevention", "licence", "well_boat"],
               "Installation and labour": ["infrastructure_capital", "infrastructure_operation", "labour"]}
CASES = {"discount_4": r"Discount rate 4\%", "discount_10": r"Discount rate 10\%",
         "semi_closed_realised_cost": "Semi-closed unit at the realised cost (68.4 MNOK + mooring, net)",
         "semi_closed_200k": "Semi-closed 200,000 fish per unit",
         "semi_closed_maintenance_2": r"Semi-closed maintenance 2\%",
         "submerged_high": "Submerged extra 3.4 MNOK per cage",
         "red_cut_accumulated": r"Red-area cut 16.94\% (PO3, PO4)"}
SYSTEM = {"conventional": "Conv", "submerged": "Sub", "semi_closed": "SC"}
REGIONS = {"South (PO1--2)": [1, 2], "West (PO3--4)": [3, 4], r"M{\o}re and Mid-Norway (PO5--7)": [5, 6, 7],
           "Helgeland to Lofoten (PO8--9)": [8, 9], "North (PO10--13)": [10, 11, 12, 13]}


def spread(values, digits=1):
    v = values.dropna()
    return f"{v.median():+.{digits}f} [{v.quantile(.1):+.{digits}f}, {v.quantile(.9):+.{digits}f}]"


def pct(share):
    return f"{100 * share:.0f}"


def write(path, caption, columns, header, body):
    lines = [f"% {caption}", rf"\begin{{tabular}}{{{columns}}}", r"\toprule", *header, *([r"\midrule"] if header else []),
             *body, r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sample_by_area(site, cycles, path):
    """Sites and cycles by production area with their conditions (the sample, Chapter 6)."""
    def row(name, s, c):
        return (f"{name} & {len(s)} & {len(c):,} & {c.stocked.min():%b %Y}--{c.stocked.max():%b %Y} & "
                f"{s.temperature_c.median():.1f} & {s.treatment_weeks_per_year.median():.1f} \\\\")
    body = [row(f"PO{po}", s, cycles[cycles.production_area.eq(po)]) for po, s in site.groupby("production_area")]
    body += [r"\midrule", row("All", site, cycles)]
    write(path, "Sites and production cycles by production area. Medians across sites: temperature at 1-15 m over "
          "the conventional cycle and treatment weeks per year under conventional production.",
          "lcclcc",
          [r"Area & Sites & Cycles & Stocked & \textdegree C & Treat. weeks/yr \\"],
          body)


def results_by_area(site, path):
    """Conventional results and the share of sites above the break-even burden, by production area (Chapter 7)."""
    def row(name, s):
        above = {a: pct((s.treatment_weeks_per_year > s[f"breakeven_{a}"].median()).mean()) for a in SINGLE}
        return (f"{name} & {len(s)} & {s.days_to_harvest_conventional.median():.0f} & {s.lcop_conventional.median():.1f} & "
                f"{above['submerged']} & {above['semi_closed']} \\\\")
    body = [row(f"PO{po}", s) for po, s in site.groupby("production_area")]
    body += [r"\midrule", row("All", site)]
    write(path, "Conventional production and the break-even burden by production area. Medians across sites: days "
          "from stocking to harvest and production cost (NOK per kg round weight) under conventional production; "
          "share of sites whose treatment burden exceeds the area's median break-even burden for submerged and "
          "semi-closed production (%).",
          "lccccc",
          [r"Area & Sites & Days & LCOP & Above Sub & Above SC \\"],
          body)


def cheapest_by_region(site, path):
    """Share of sites where each of conventional, submerged and semi-closed is cheapest, by region."""
    def row(name, s):
        return f"{name} & {len(s)} & " + " & ".join(pct(s.cheapest.eq(x).mean()) for x in SYSTEM) + r" \\"
    body = [row(name, site[site.production_area.isin(areas)]) for name, areas in REGIONS.items()]
    body += [r"\midrule", row("All", site)]
    write(path, "Cheapest system by region: share of sites where conventional, submerged or semi-closed production "
          "has the lowest levelised cost (%; site mean over its cycles). Regions group the production areas.",
          "lcccc", ["Region & Sites & " + " & ".join(SYSTEM.values()) + r" \\"], body)


def cycle_accounts(summary, key, path, strategies=("conventional", "submerged", "semi_closed", "sc_1kg_submerged")):
    """Cost per kg by item for one cycle, profit at the price scenarios, and the biology behind it."""
    s = summary[summary.key.eq(key)].set_index("scenario_id").loc[list(strategies)]
    items = ["feed", "smolts", "treatments", "harvest", "other_operating", "labour", "infrastructure_capital",
             "infrastructure_operation", "licence", "well_boat", "lice_prevention"]
    names = {**ITEM_LABEL, "harvest": "Harvest and freight", "other_operating": "Other operating costs and insurance"}
    def line(name, values, fmt="{:.2f}"):
        return f"{name} & " + " & ".join(fmt.format(v) for v in values) + r" \\"
    body = [line(names[i], s[f"lcop_{i}"]) for i in items]
    body += [r"\midrule", line(r"\textbf{Production cost (LCOP)}", s.lcop_nok_per_kg_round)]
    body += [line(f"Profit at {p} NOK/kg", p - s.lcop_nok_per_kg_round, "{:+.2f}") for p in PRICES]
    body += [r"\midrule", line("Days to harvest", s.days_to_harvest, "{:.0f}"),
             line("Treatment weeks", s.treatment_weeks, "{:.0f}"),
             line(r"Mortality, background (\%)", s.background_deaths_percent, "{:.1f}"),
             line(r"Mortality, treatments (\%)", s.treatment_deaths_percent, "{:.1f}"),
             line("Harvest (t round weight)", s.round_t_per_cycle, "{:,.0f}"),
             line("Harvest per year of site use (t)", s.round_t_per_year, "{:,.0f}")]
    name, stocked = s.locality_name.iloc[0], pd.Timestamp(s.stocked.iloc[0])
    write(path, f"Accounts of one production cycle: {name} ({s.locality_id.iloc[0]}), stocked {stocked:%B %Y}. "
          "Levelised cost per kg round weight by item (2025 NOK), profit per kg at the price scenarios, and the "
          "biology behind the numbers.",
          "l" + "r" * len(strategies), ["Item & " + " & ".join(LABEL[x] for x in strategies) + r" \\"], body)


def main_results(site, path):
    """Panel A: cost gap and biological differences per strategy. Panel B: partial budget by item."""
    # Seven columns: panel A uses five of them (one empty), panel B has one column per alternative.
    body = [r"\multicolumn{7}{l}{\textit{A. Levelised cost minus conventional, and biological differences (median across sites)}} \\",
            r"Strategy & Cost gap (NOK/kg) & Cheaper (\% of sites) & Treatment weeks & Days to harvest & Mortality (pp) & \\",
            r"\midrule"]
    for a in ALTERNATIVES:
        body.append(f"{LABEL[a]} & {spread(site[f'gap_{a}'])} & {pct((site[f'gap_{a}'] < 0).mean())} & "
                    f"{site[f'diff_treatment_weeks_{a}'].median():+.1f} & {site[f'diff_days_{a}'].median():+.0f} & "
                    f"{site[f'diff_mortality_{a}'].median():+.1f} & \\\\")
    body += [r"\midrule", r"\multicolumn{7}{l}{\textit{B. Median difference by cost item (NOK/kg)}} \\",
             "Item & " + " & ".join(LABEL[a] for a in ALTERNATIVES) + r" \\", r"\midrule"]
    for group, items in ITEM_GROUPS.items():
        body.append(rf"\multicolumn{{7}}{{l}}{{{group}}} \\")
        for item in items:
            body.append(f"\\quad {ITEM_LABEL[item]} & " + " & ".join(f"{site[f'gap_{item}_{a}'].median():+.2f}" for a in ALTERNATIVES) + r" \\")
    body += [r"\midrule", "Total & " + " & ".join(f"{site[f'gap_{a}'].median():+.2f}" for a in ALTERNATIVES) + r" \\"]
    write(path, "Strategies against conventional production across sites. A: levelised cost minus conventional "
          "(NOK per kg round weight; median [10th, 90th percentile]), share of sites where the strategy is cheaper, "
          "and the median difference in treatment weeks, days to harvest and mortality (percentage points). "
          "B: median difference by cost item. Harvest, insurance and other operating costs are equal per kg for all "
          "strategies and omitted; item medians need not sum to the median total.",
          "lcccccc", [], body)


def site_regression(site, path, outcomes=("submerged", "semi_closed", "sc_1kg_submerged")):
    """OLS of the site cost gap on site conditions, robust (HC1) standard errors."""
    d = site.assign(log_exposure=np.log(site.lice_exposure_ratio)).dropna(subset=["temperature_c", "treatment_weeks_per_year", "log_exposure", "lat"])
    regressors = {"treatment_weeks_per_year": "Treatment weeks per year", "temperature_c": r"Temperature (\textdegree C)",
                  "log_exposure": r"$\ln R$ (lice at depth relative to surface)", "lat": r"Latitude (\textdegree N)"}
    fits = {}
    for a in outcomes:
        x = [r for r in regressors if r != "log_exposure" or "submerged" in a]
        fits[a] = sm.OLS(d[f"gap_{a}"], sm.add_constant(d[x])).fit(cov_type="HC1")
    def cell(fit, name):
        if name not in fit.params:
            return ""
        p = fit.pvalues[name]
        star = "***" if p < .001 else "**" if p < .01 else "*" if p < .05 else ""
        return f"{fit.params[name]:.3f}{star} ({fit.bse[name]:.3f})"
    body = [f"{label} & " + " & ".join(cell(fits[a], name) for a in outcomes) + r" \\" for name, label in regressors.items()]
    body += [f"Constant & " + " & ".join(cell(f, "const") for f in fits.values()) + r" \\", r"\midrule",
             "Sites & " + " & ".join(f"{int(f.nobs)}" for f in fits.values()) + r" \\",
             "$R^2$ & " + " & ".join(f"{f.rsquared:.2f}" for f in fits.values()) + r" \\"]
    write(path, "Site cost gap to conventional (NOK per kg round weight) regressed on site conditions: OLS across "
          "sites, heteroskedasticity-robust standard errors in parentheses; * p<0.05, ** p<0.01, *** p<0.001. "
          "The regressors are inputs to the same model, so the table describes how the modelled gap responds to "
          "site conditions, not an empirical relationship.",
          "l" + "c" * len(outcomes), ["& " + " & ".join(LABEL[a] for a in outcomes) + r" \\"], body)
    return fits


def decision_rules(site, breakeven_thresholds, path):
    """How well rules on public information pick the cheapest of conventional, submerged and semi-closed."""
    scores = decisions.evaluate(site, decisions.rules(site, breakeven_thresholds))
    body = [f"{name} & {pct(r.right)} & {r.saving:+.2f} & {pct(r.share_conventional)} / {pct(r.share_submerged)} / {pct(r.share_semi_closed)} \\\\"
            for name, r in scores.iterrows()]
    write(path, "Choosing a system from public information. Each rule picks conventional, submerged or semi-closed "
          "production at every site; right: share of sites where the pick is the cheapest of the three in the model; "
          "saving: mean levelised cost saved against always choosing conventional (NOK per kg round weight). "
          f"Break-even thresholds: {breakeven_thresholds['submerged']:.1f} (Sub) and {breakeven_thresholds['semi_closed']:.1f} (SC) "
          "treatment weeks per year, the medians across sites. Tuned thresholds are chosen on the other production "
          "areas and applied to the area left out; the area majority leaves the site itself out.",
          "lccc", [r"Rule & Right (\%) & Saving & Chosen Conv / Sub / SC (\%) \\"], body)
    return scores


def eav_by_price(site, path):
    """Equivalent annual value per strategy at the price scenarios, with the share of sites in profit."""
    strategies = ["conventional", *ALTERNATIVES]
    body = []
    for s in strategies:
        cells = [f"{site[f'eav{p}_{s}'].median():+.1f} & {pct((site[f'eav{p}_{s}'] > 0).mean())}" for p in PRICES]
        body.append(f"{LABEL[s]} & " + " & ".join(cells) + r" \\")
    write(path, "Equivalent annual value of a site by strategy at the price scenarios (MNOK per year of site use, "
          "2025 NOK): median across sites and the share of sites with a positive value (%). Staged strategies "
          "count output per year of the grow-out site's occupancy, so a shorter grow-out raises their annual value "
          "even where their cost per kg is higher.",
          "lcccccc", [r"& \multicolumn{2}{c}{60 NOK/kg} & \multicolumn{2}{c}{80 NOK/kg} & \multicolumn{2}{c}{100 NOK/kg} \\",
                      r"Strategy & Median & Positive & Median & Positive & Median & Positive \\"], body)


def breakeven_table(site, national, parameters, path):
    """Break-even treatment burden per strategy across sites, and the link to Chapter 5."""
    body = []
    for a in ALTERNATIVES:
        b = site[f"breakeven_{a}"].dropna()
        med = b.quantile(.5, interpolation="nearest")  # 'nearest': quantiles stay finite or inf, never a mix
        median = f"{med:.1f}" if np.isfinite(med) else "$>$30"
        p10, p90 = (f"{q:.1f}" if np.isfinite(q) else "$>$30" for q in (b.quantile(.1, interpolation="nearest"), b.quantile(.9, interpolation="nearest")))
        own = pct((site.treatment_weeks_per_year.reindex(b.index) > b).mean())
        predicted = pct((site.predicted_treatment_weeks_per_year.reindex(b.index) > b).mean())
        temp = f"{temperature_at(med, parameters):.1f}" if np.isfinite(med) else ""
        above = pct((national > med).mean()) if np.isfinite(med) else "0"
        body.append(f"{LABEL[a]} & {median} [{p10}, {p90}] & {pct(np.isinf(b).mean())} & "
                    f"{site[f'gap_at_zero_burden_{a}'].median():+.1f} & {own} & {predicted} & {temp} & {above} \\\\")
    write(path, "Break-even treatment burden: the treatment weeks per year at which a strategy costs the same as "
          "conventional production, per site (median over its cycles; a sweep from 0 to 30 weeks; median [10th, "
          "90th percentile] across sites). None: share of sites with no break-even within 30 weeks. Gap at 0: cost "
          "gap without any treatment. Above: share of sites whose reported burden, or whose burden predicted from "
          "site characteristics (Chapter 5), exceeds the site's own break-even. Temperature: the temperature of a "
          "typical Chapter 5 site whose expected burden equals the median break-even; national: share of "
          "conventional site-years 2024-2025 with a burden above the median break-even.",
          "lccccccc", [r"Strategy & Break-even (weeks/yr) & None (\%) & Gap at 0 & Above, reported (\%) & "
                       r"Above, predicted (\%) & \textdegree C & National (\%) \\"], body)


def sensitivity(site, cycles, sensitivity_runs, removal_runs, path):
    """Cost gap medians and the cheapest-system shares under each sensitivity case."""
    site_of = cycles.locality_id
    def shares(frame):
        c = cheapest(frame)
        return " & ".join(pct(c.eq(s).mean()) for s in ["conventional", *SINGLE])
    def row(name, g):
        return f"{name} & {g.gap_submerged.median():+.2f} & {g.gap_semi_closed.median():+.2f} & {shares(g)} \\\\"
    body = [row("Base case", site)]
    for case, name in CASES.items():
        d = sensitivity_runs[sensitivity_runs.case_id.eq(case) & sensitivity_runs.key.isin(cycles.index)]
        wide = d.pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_round")
        g = wide[SINGLE].sub(wide.conventional, axis=0).add_prefix("gap_").join(site_of).groupby("locality_id").mean()
        body.append(row(name, g))
    for beta in (0.25, 1.0):
        d = removal_runs[removal_runs.beta.eq(beta) & removal_runs.key.isin(cycles.index)]
        wide = d.pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_round")
        g = (wide[["submerged"]].sub(wide.conventional, axis=0).add_prefix("gap_").join(site_of).groupby("locality_id").mean()
             .join(site.gap_semi_closed))
        body.append(row(rf"Submerged keeps $R^{{{beta:g}}}$ of the treatment weeks", g))
    write(path, "Sensitivity of the comparison to one assumption at a time: median cost gap to conventional across "
          "sites (NOK per kg round weight) and the share of sites where each of conventional, submerged and "
          "semi-closed production is cheapest (%).",
          "lccccc", [r"Case & Sub gap & SC gap & Conv & Sub & SC \\"], body)
