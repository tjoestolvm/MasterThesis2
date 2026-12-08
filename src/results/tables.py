"""LaTeX tables for the results chapter (bare booktabs tabulars; the suggested caption is a comment on top).

All statistics are across sites unless the table says otherwise. Spread = median [10th, 90th percentile].
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from .style import STRATEGIES as STYLE, ALTERNATIVES
from .sites import SINGLE, PRICES, STRATEGIES as ALL_STRATEGIES, temperature_at
from .context import REGIONS as CONTEXT_REGIONS
from . import decisions
from economics.cashflows import CATEGORIES
from economics.parameters import value
from economics.sensitivity import LEVELS

LABEL = {sid: label.replace("→", r"$\to$") for sid, (label, _, _) in STYLE.items()}
ITEM_LABEL = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "lice_prevention": "Lice prevention",
              "licence": "Licence (MTB)", "well_boat": "Well-boat (split, transfer)", "labour": "Labour",
              "infrastructure_capital": "Capital", "infrastructure_operation": "Maintenance and energy"}
ITEM_GROUPS = {"Operating items": ["feed", "smolts", "treatments", "lice_prevention", "licence", "well_boat"],
               "Installation and labour": ["infrastructure_capital", "infrastructure_operation", "labour"]}
SYSTEM = {"conventional": "Conv", "submerged": "Sub", "semi_closed": "CCS"}
# context.REGIONS with LaTeX dashes and letters
REGIONS = {name.replace("–", "--").replace("ø", r"{\o}"): areas for name, areas in CONTEXT_REGIONS.items()}


def spread(values, digits=1):
    """Median [10th, 90th percentile] of the values, signed."""
    v = values.dropna()
    return f"{v.median():+.{digits}f} [{v.quantile(.1):+.{digits}f}, {v.quantile(.9):+.{digits}f}]"


def pct(share):
    """A share as a whole percentage, without the sign."""
    return f"{100 * share:.0f}"


def write(path, caption, columns, header, body):
    """A booktabs tabular with the suggested caption as a comment on the first line."""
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
          "closed production (%).",
          "lccccc",
          [r"Area & Sites & Days & LCOP & Above Sub & Above CCS \\"],
          body)


def cheapest_by_region(site, path):
    """Share of sites where each of conventional, submerged and closed is cheapest, by region."""
    def row(name, s):
        return f"{name} & {len(s)} & " + " & ".join(pct(s.cheapest.eq(x).mean()) for x in SYSTEM) + r" \\"
    body = [row(name, site[site.production_area.isin(areas)]) for name, areas in REGIONS.items()]
    body += [r"\midrule", row("All", site)]
    write(path, "Cheapest system by region: share of sites where conventional, submerged or closed production "
          "has the lowest levelised cost (%; site mean over its cycles). Regions group the production areas.",
          "lcccc", ["Region & Sites & " + " & ".join(SYSTEM.values()) + r" \\"], body)


def winner_stability(site, pairs, path):
    """By region: share of sites whose cheapest system (of conventional, submerged and closed) is the same
    in every cycle, and the extra cost in the next cycle of repeating the last cycle's cheapest system, against
    always choosing conventional."""
    def row(name, s, p):
        multi = s[s.cycles > 1]
        cells = [str(len(multi)), pct((~multi.cheapest_changes.astype(bool)).mean()),
                 f"{p.cost_previous.mean():.2f}", f"{p.cost_conventional.mean():.2f}"]
        return f"{name} & " + " & ".join(cells) + r" \\"
    body = [row(name, site[site.production_area.isin(a)], pairs[pairs.production_area.isin(a)])
            for name, a in REGIONS.items()]
    body += [r"\midrule", row("All", site, pairs)]
    write(path, "Is the cheapest system the same from cycle to cycle? Sites with two or more compared cycles; the "
          "cheapest of conventional, submerged and closed production in each cycle. Extra cost: NOK per kg round "
          "weight above the cheapest system of the next cycle at the same site, mean over pairs of consecutive cycles, "
          "if the system that was cheapest in the last cycle is chosen again, or if conventional is always chosen.",
          "lrrrr",
          [r" & & & \multicolumn{2}{c}{Extra cost in the next cycle (NOK/kg)} \\ \cmidrule(l){4-5}",
           r"Region & Sites & Same cheapest system in every cycle (\%) & Repeat last cycle's cheapest & "
           r"Always conventional \\"], body)


def winner_transitions(pairs, path):
    """Which system is cheapest in the next cycle at the same site, given the cheapest in a cycle (row shares of
    the pairs of consecutive cycles), and the extra cost of choosing the same system again."""
    order = list(SYSTEM)
    counts = pd.crosstab(pairs.winner, pairs.next_winner).reindex(index=order, columns=order, fill_value=0)
    def row(name, p, c):
        cells = [f"{100 * v / c.sum():.0f}\\% ({v})" for v in c]
        return f"{name} & {len(p)} & " + " & ".join(cells) + f" & {p.cost_previous.mean():.2f} \\\\"
    body = [row(SYSTEM[s], pairs[pairs.winner.eq(s)], counts.loc[s]) for s in order]
    body += [r"\midrule", row("All", pairs, counts.sum())]
    write(path, "From one cycle to the next: given the system that is cheapest in a cycle (rows), the share of cases "
          "where each system is cheapest in the next cycle at the same site (% of the row, number of pairs of "
          "consecutive cycles in brackets). The diagonal is the share where the same system wins again. Extra cost: "
          "NOK per kg round weight above the next cycle's cheapest system if the row's system is chosen again (mean).",
          "lrrrrr",
          [r" & & \multicolumn{3}{c}{Cheapest in the next cycle} & \\ \cmidrule(lr){3-5}",
           r"Cheapest in a cycle & Pairs & " + " & ".join(SYSTEM.values()) + r" & Extra cost if repeated \\"], body)


def cycle_accounts(summary, key, path, strategies=("conventional", "submerged", "semi_closed", "sc_1kg_submerged")):
    """Cost per kg by item for one cycle, profit at the price scenarios, and the biology behind it."""
    s = summary[summary.key.eq(key)].set_index("scenario_id").loc[list(strategies)]
    items = CATEGORIES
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
    """How well rules on public information pick the cheapest of conventional, submerged and closed."""
    scores = decisions.evaluate(site, decisions.rules(site, breakeven_thresholds))
    body = [f"{name} & {pct(r.right)} & {r.saving:+.2f} & {pct(r.share_conventional)} / {pct(r.share_submerged)} / {pct(r.share_semi_closed)} \\\\"
            for name, r in scores.iterrows()]
    write(path, "Choosing a system from public information. Each rule picks conventional, submerged or closed "
          "production at every site; right: share of sites where the pick is the cheapest of the three in the model; "
          "saving: mean levelised cost saved against always choosing conventional (NOK per kg round weight). "
          f"Break-even thresholds: {breakeven_thresholds['submerged']:.1f} (Sub) and {breakeven_thresholds['semi_closed']:.1f} (CCS) "
          "treatment weeks per year, the medians across sites. Tuned thresholds are chosen on the other production "
          "areas and applied to the area left out; the area majority leaves the site itself out.",
          "lccc", [r"Rule & Right (\%) & Saving & Chosen Conv / Sub / CCS (\%) \\"], body)
    return scores


def eav_by_price(site, path):
    """Equivalent annual value per strategy at the price scenarios, with the share of sites in profit."""
    strategies = ALL_STRATEGIES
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


def breakeven_table(site, national, parameters, sweep_reach, path):
    """Break-even treatment burden per strategy across sites, and the link to Chapter 5.

    sweep_reach: (lowest, highest) realised burden of the conventional cohort at the top of the sweep."""
    body = []
    for a in ALTERNATIVES:
        b = site[f"breakeven_{a}"].dropna()
        med = b.quantile(.5, interpolation="nearest")  # 'nearest': quantiles stay finite or inf, never a mix
        median = f"{med:.1f}" if np.isfinite(med) else "none"
        p10, p90 = (f"{q:.1f}" if np.isfinite(q) else "none" for q in (b.quantile(.1, interpolation="nearest"), b.quantile(.9, interpolation="nearest")))
        own = pct((site.treatment_weeks_per_year.reindex(b.index) > b).mean())
        predicted = pct((site.predicted_treatment_weeks_per_year.reindex(b.index) > b).mean())
        temp = f"{temperature_at(med, parameters):.1f}" if np.isfinite(med) else ""
        above = pct((national > med).mean()) if np.isfinite(med) else "0"
        body.append(f"{LABEL[a]} & {median} [{p10}, {p90}] & {pct(np.isinf(b).mean())} & "
                    f"{site[f'gap_at_zero_burden_{a}'].median():+.1f} & {own} & {predicted} & {temp} & {above} \\\\")
    write(path, "Break-even treatment burden: the treatment weeks per year at which a strategy costs the same as "
          "conventional production, per site (median over its cycles; the realised weeks per year with fish of the "
          f"conventional cohort in a sweep of 0 to 30 scheduled weeks, which reaches {sweep_reach[0]:.0f}-{sweep_reach[1]:.0f} weeks; median [10th, "
          "90th percentile] across sites). None: share of sites with no break-even within the sweep. Gap at 0: cost "
          "gap without any treatment. Above: share of sites whose reported burden, or whose burden predicted from "
          "site characteristics (Chapter 5), exceeds the site's own break-even. Temperature: the temperature of a "
          "typical Chapter 5 site whose expected burden equals the median break-even; national: share of "
          "conventional site-years 2024-2025 with a burden above the median break-even.",
          "lccccccc", [r"Strategy & Break-even (weeks/yr) & None (\%) & Gap at 0 & Above, reported (\%) & "
                       r"Above, predicted (\%) & \textdegree C & National (\%) \\"], body)


def _show(factor, k, params):
    """A factor's value in its display unit: a multiplier of the base, or the reference parameter's value."""
    if not np.isfinite(k):
        return "never"
    if factor.get("show") == "value":
        return factor["format"].format(k * value(params, factor["reference"])).replace("%", r"\%")
    return rf"$\times${k:.2f}"


def _case_rows(summary, strategies, cell):
    """Table rows per case (base, main assumptions, prices) with one or more cells per strategy."""
    body, group = [], None
    for case_id, d in summary.groupby("case_id", sort=False):
        d = d.set_index("scenario_id")
        g = d.group.iloc[0]
        if g != group:
            if group is not None:
                body.append(r"\midrule")
            if g != "base":
                body.append(rf"\multicolumn{{1}}{{l}}{{\textit{{{'Main assumptions' if g == 'assumption' else 'Discount rate and costs'}}}}} \\")
            group = g
        name = _tex(d.label.iloc[0]) if g == "base" else r"\quad " + _tex(d.label.iloc[0])
        body.append(f"{name} & " + " & ".join(cell(d.loc[s]) for s in strategies) + r" \\")
    return body


def _breakeven_cell(r):
    if pd.isna(r.breakeven_median):
        return "--"
    return f"{r.breakeven_median:.1f}" if np.isfinite(r.breakeven_median) else "none"


def assumption_cases(summary, strategies, path, caption):
    """Per case: share of sites where each strategy is cheaper than conventional and its median break-even burden."""
    head = " & ".join(rf"\multicolumn{{3}}{{c}}{{{LABEL[s]}}}" for s in strategies)
    rules = "".join(rf"\cmidrule(lr){{{2 + 3 * i}-{4 + 3 * i}}}" for i in range(len(strategies)))
    sub = " & ".join(r"Cheaper (\%) & Break-even & Rank" for _ in strategies)
    write(path, caption, "l" + "ccc" * len(strategies), [rf"Case & {head} \\", rules, rf" & {sub} \\"],
          _case_rows(summary, strategies,
                     lambda r: f"{pct(r.share_cheaper)} & {_breakeven_cell(r)} & "
                               + ("--" if r.case_id == "base" else f"{r.rank_correlation:.2f}")))


def assumption_gaps(summary, path):
    """Median site cost gap to conventional per case and alternative (appendix)."""
    write(path, "Sensitivity of the cost gap to conventional production: median across sites, NOK per kg round weight "
          "(negative = cheaper than conventional), in the base case, each main-assumption case and each price at its "
          "low and high value, one at a time. In a biological case the strategies the change does not concern keep "
          "their base gap.",
          "l" + "c" * len(ALTERNATIVES), ["Case & " + " & ".join(LABEL[a] for a in ALTERNATIVES) + r" \\"],
          _case_rows(summary, ALTERNATIVES, lambda r: f"{r.median_gap:+.2f}"))


def switching_values(summary, spec, params, path):
    """Per factor and alternative: share of sites dearer than conventional and the value they need to break even."""
    factors = {f["id"]: f for f in spec["factors"]}
    body, last = [], None
    for r in summary.itertuples():
        f = factors[r.factor]
        if last is not None and r.factor != last:
            body.append(r"\midrule")
        base = f.get("table", {})
        name = f"{f['label']} (base {_tex(base['format'].format(value(params, f['reference']) * base['scale']))})" if r.factor != last else ""
        last = r.factor
        needed = ("--" if pd.isna(r.needed_median) else
                  f"{_show(f, r.needed_median, params)} [{_show(f, r.needed_q25, params)}, {_show(f, r.needed_q75, params)}]")
        never = "--" if pd.isna(r.never_share) else pct(r.never_share)
        body.append(f"{name} & {LABEL[r.scenario_id]} & {pct(r.dearer_share)} & {needed} & {never} \\\\")
    write(path, "Switching values: the value of each factor at which an alternative costs the same as conventional "
          "production, all else at the base. Share of sites where the alternative is dearer at the base (%); the value "
          "those sites need (median [25th, 75th percentile] across them; never = no value reaches it); share of them "
          "that never break even (%).",
          "llccc", [r"Factor (base) & Strategy & Dearer (\%) & Needed value & Never (\%) \\"], body)


def _tex(text):
    """Plain text from the config made safe for LaTeX."""
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"), ("$", r"\$")):
        text = text.replace(a, b)
    return text


def sensitivity_factors(spec, params, path):
    """The cases and factors of the sensitivity analysis with their base, low and high values (Chapter 6; the
    layout of the table as edited in the thesis)."""
    rag = r"\raggedright\arraybackslash"
    span = rf"\multicolumn{{2}}{{>{{{rag}}}p{{6.95cm}}}}"
    body = [r"\multicolumn{4}{l}{\textbf{Main assumptions}} \\", r"\addlinespace[3pt]"]
    for c in spec["cases"]:
        name = f"{_tex(c['label'])} ({c['assumption']})" if c.get("assumption") else _tex(c["label"])
        if any(lv in c for lv in LEVELS):
            values = " & ".join(_tex(c[lv]["label"]) if lv in c else "--" for lv in LEVELS)
        else:
            values = f"{span}{{{_tex(c['alternative'])}}}"
        body += [rf"{name} & {_tex(c['base'])} & {values} \\", r"\addlinespace[3pt]"]
    body += [r"\addlinespace[2pt]", r"\midrule", r"\multicolumn{4}{l}{\textbf{Discount rate and costs}} \\",
             r"\addlinespace[3pt]"]
    for f in spec["factors"]:
        if not any(lv in f for lv in LEVELS):
            continue
        t = f.get("table", {})
        base = t["base_note"] if "base_note" in t else t["format"].format(value(params, f["reference"]) * t["scale"])
        levels = " & ".join((rf"${_tex(f[lv]['label'])}$" if "multiplier" in f[lv] else _tex(f[lv]["label"]))
                            if lv in f else "--" for lv in LEVELS)
        body += [rf"{f['label']} & {_tex(base)} & {levels} \\", r"\addlinespace[3pt]"]
    body = body[:-1]  # no space before the bottom rule
    lines = ["% Sensitivity analysis: the two main assumptions (Section 6.6), the discount rate and each cost at a low "
             "and a high value, evaluated one at a time (2025 NOK).",
             r"\renewcommand{\arraystretch}{1.2}", r"\setlength{\tabcolsep}{5pt}",
             rf"\begin{{tabular}}{{>{{{rag}\setlength{{\leftskip}}{{0.2cm}}}}p{{4.5cm}}"
             rf">{{{rag}}}p{{3.3cm}}>{{{rag}}}p{{3.3cm}}>{{{rag}}}p{{3.3cm}}}}",
             r"\toprule",
             r"\multicolumn{1}{l}{\textbf{Parameter}} & \textbf{Base case} & \textbf{Low} & \textbf{High} \\",
             r"\midrule", *body, r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _spaced(rows):
    """Table rows with a little space between them (\\addlinespace)."""
    out = []
    for i, row in enumerate(rows):
        out += [r"\addlinespace"] * (i > 0) + [row]
    return out


ACCOUNT_GROUPS = {
    "Operating costs": [("feed", "Feed"), ("smolts", "Smolts"), ("treatments", "Lice treatments"),
                        ("lice_prevention", "Preventive lice measures (cleaner fish, skirts)"),
                        ("well_boat", "Well-boat (split, transfer)"), ("harvest", "Harvest and freight"),
                        ("other_operating", "Other operating costs"), ("insurance", "Insurance")],
    "Labour": [("labour_base", "Base staffing (output-based)"), ("labour_extra_staff", "Extra staff, closed unit")],
    "Capital charge (depreciation and interest)": [
        ("capital_site", "Feed barge and workboats"), ("capital_cages", "Open-net cages (ring, mooring, net, equipment)"),
        ("capital_submergence", "Submergence equipment"), ("capital_semi_closed_unit", "Closed unit")],
    "Maintenance and energy": [
        ("maintenance_site", "Maintenance, feed barge and workboats"), ("maintenance_cages", "Maintenance, open-net cages"),
        ("maintenance_submergence", "Maintenance, submergence equipment"),
        ("maintenance_semi_closed_unit", "Maintenance, closed unit"), ("energy", "Energy (pumping)")],
    "Licence": [("licence", "Licence (MTB): price x discount rate per tonne-year")],
}


def strategy_accounts(components, summary, path, price=80):
    """Accounts of the seven strategies side by side: revenue at `price`, every cost component and the
    result, each in NOK per kg round weight with the cycle's present value in MNOK in brackets, and the
    output and equivalent annual value per year of site use.

    Values are means across sites (each site the mean over its compared cycles), so the components add
    up to the group subtotals and the total; per kg values are levelised (present value of cost over
    present value of kg).
    """
    strategies = ALL_STRATEGIES
    items = [i for group in ACCOUNT_GROUPS.values() for i, _ in group]
    def means(frame, columns):
        site = frame.groupby(["scenario_id", "locality_id"])[columns].mean()
        return site.groupby(level="scenario_id").mean().loc[strategies]
    pv = means(components, [*items, "pv_round_kg"])
    m = means(summary, ["round_t_per_cycle", "round_t_per_year", "cycle_weeks", f"eav_mnok_per_year_at_{price}"])
    kg = pv.pop("pv_round_kg")
    def cells(values_pv, fmt="{:.2f}", sign=False):
        f = "{:+.2f}" if sign else fmt
        return " & ".join(f"{f.format(v / k)} ({v / 1e6:{'+' if sign else ''}.1f})" for v, k in zip(values_pv, kg))
    def line(name, values_pv, bold=False, sign=False):
        name = rf"\textbf{{{name}}}" if bold else name
        return f"{name} & {cells(values_pv, sign=sign)} \\\\"
    n = len(strategies) + 1
    revenue = price * kg
    body = [line(f"Revenue ({price} NOK/kg)", revenue, bold=True), r"\midrule"]
    for group, rows in ACCOUNT_GROUPS.items():
        body.append(rf"\multicolumn{{{n}}}{{l}}{{\textit{{{group}}}}} \\")
        body += [line(rf"\quad {label}", pv[i]) for i, label in rows]
        if len(rows) > 1:
            body.append(line(rf"\quad Sum {group.split(' (')[0].lower()}", pv[[i for i, _ in rows]].sum(axis=1)))
    total = pv[items].sum(axis=1)
    body += [r"\midrule", line("Total cost (LCOP)", total, bold=True),
             line("Result", revenue - total, bold=True, sign=True), r"\midrule",
             rf"\multicolumn{{{n}}}{{l}}{{\textit{{Output and value}}}} \\",
             r"\quad Harvest per cycle (t round weight) & " + " & ".join(f"{v:,.0f}" for v in m.round_t_per_cycle) + r" \\",
             r"\quad Weeks of site use per cycle & " + " & ".join(f"{v:.0f}" for v in m.cycle_weeks) + r" \\",
             r"\quad Harvest per year of site use (t) & " + " & ".join(f"{v:,.0f}" for v in m.round_t_per_year) + r" \\",
             rf"\quad \textbf{{Equivalent annual value at {price} NOK/kg (MNOK/yr)}} & "
             + " & ".join(f"{v:+.1f}" for v in m[f"eav_mnok_per_year_at_{price}"]) + r" \\"]
    write(path, f"Accounts of the strategies side by side at a salmon price of {price} NOK per kg round weight (2025 NOK). "
          "Each cell is NOK per kg round weight (levelised: present value of the cost over the present value of the "
          "output), with the cycle's present value at stocking in MNOK in brackets. Means across sites (each site the "
          "mean over its compared cycles), so the components add up to the subtotals and the total. Capital, "
          "maintenance and labour are split by removing one group of parameters at a time in the ledger (exact, since "
          "the ledger is linear in them). Staged strategies count site use as the grow-out site's occupancy.",
          "l" + "r" * len(strategies), ["Item & " + " & ".join(LABEL[x] for x in strategies) + r" \\"], body)
