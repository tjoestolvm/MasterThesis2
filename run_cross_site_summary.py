"""Summary tables and figures across all complete cycles (outputs/all_cycles, run_all.py).

A cycle is included only if every strategy reached harvest, so all rows are matched comparisons.
Writes to outputs/all_cycles/tables/:
  table_cycles.tex        cycles by production area: number, stocking period, temperature, treatment burden
  table_main.tex          per strategy, in three groups: cost gap to conventional and biological differences
  table_staged.tex        2 x 2 design of the staged strategies: grow-out x transfer weight
  table_sensitivity.tex   median cost gap by sensitivity case, incl. the submerged removal rule
  table_budget.tex        partial budget: median gap to conventional by cost item
  gap_by_cycle, biology_differences, gap_against_burden, example_cycle, breakeven_sites,
  map_submerged_gap       figures (.pdf and .png)
"""
from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from scenarios.figures import STRATEGIES, GROUPS, ALTERNATIVES
from scenarios import results_figures as rf
from scenarios.results_figures import gaps

RUNS = ROOT / "outputs/all_cycles"
OUT = RUNS / "tables"
LABEL = {sid: label.replace("→", r"$\to$") for sid, (label, _, _) in STRATEGIES.items()}
GROUP_LABEL = {"One system": "One system for the whole cycle", "SC nursery, then open": "Semi-closed nursery, then open",
               "SC nursery, then submerged": "Semi-closed nursery, then submerged"}
ITEMS = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "labour": "Labour",
         "infrastructure_capital": "Capital", "infrastructure_operation": "Maintenance and energy",
         "licence": "Licence (MTB)", "well_boat": "Well-boat (split, transfer)", "lice_prevention": "Lice prevention"}
CASES = {"discount_4": r"Discount rate 4\%", "discount_10": r"Discount rate 10\%",
         "semi_closed_realised_cost": "Semi-closed at realised cost (66.4 MNOK + mooring, net)",
         "semi_closed_200k": "Semi-closed 200,000 fish per unit",
         "semi_closed_maintenance_2": r"Semi-closed maintenance 2\%",
         "submerged_high": "Submerged extra 3.3 MNOK per cage",
         "red_cut_accumulated": r"Red-area cut 16.94\% (PO3, PO4)"}


def complete():
    data = pd.read_csv(RUNS / "summary.csv", parse_dates=["stocked"])
    excluded = set(pd.read_csv(RUNS / "excluded.csv").key)
    return data[~data.key.isin(excluded)]


def spread(values):
    """Median with the 10th and 90th percentiles."""
    return f"{values.median():+.1f} [{values.quantile(.1):+.1f}, {values.quantile(.9):+.1f}]"


def write_table(path, caption, label, header, body, columns):
    lines = [r"\begin{table}[H]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}", r"\small",
             rf"\begin{{tabular}}{{{columns}}}", r"\hline", *header, r"\hline", *body, r"\hline",
             r"\end{tabular}", r"\end{table}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cycles_table(data):
    conv = data[data.scenario_id.eq("conventional")].set_index("key")
    conv["burden"] = rf.treatment_burden(data)
    def row(name, g):
        return (f"{name} & {len(g)} & {g.stocked.min():%b %Y}--{g.stocked.max():%b %Y} & "
                f"{g.mean_temperature_c.mean():.1f} & {g.burden.median():.1f} \\\\")
    body = [row(f"PO{po}", g) for po, g in conv.groupby("production_area_code")]
    body += [r"\hline", row("All", conv)]
    write_table(OUT / "table_cycles.tex",
                "Production cycles simulated, by production area: complete cycles at conventional sites stocked "
                "from January 2021, mean temperature at 1--15~m over the conventional cycle, and the median number "
                "of weeks with reported treatments per year under conventional production.",
                "tab:res-cycles", [r"Area & Cycles & Stocked & Temperature (\textdegree C) & Treatment weeks/yr \\"],
                body, "lcccc")


def main_table(data):
    cost = gaps(data)
    weeks, days = gaps(data, "treatment_weeks"), gaps(data, "days_to_harvest")
    body = []
    for group, ids in GROUPS.items():
        body.append(rf"\multicolumn{{5}}{{l}}{{\textit{{{GROUP_LABEL[group]}}}}} \\")
        for sid in ids:
            body.append(f"{LABEL[sid]} & {spread(cost[sid])} & {100 * (cost[sid] < 0).mean():.0f} & "
                        f"{weeks[sid].median():+.0f} & {days[sid].median():+.0f} \\\\")
    write_table(OUT / "table_main.tex",
                "Strategies against conventional production. Cost gap: levelised production cost minus conventional "
                "(NOK per kg gutted), median across cycles with the 10th and 90th percentiles; cheaper: share of "
                r"cycles where the strategy costs less (\%); treatment weeks and days to harvest: median difference.",
                "tab:res-main", [r"Strategy & Cost gap & Cheaper (\%) & Treatment weeks & Days to harvest \\"],
                body, "lcccc")


def staged_table(data):
    cost = gaps(data)
    body = [f"{name} & {spread(cost[f'sc_1kg_{growout}'])} & {spread(cost[f'sc_2kg_{growout}'])} \\\\"
            for growout, name in (("open", "Open net"), ("submerged", "Submerged"))]
    write_table(OUT / "table_staged.tex",
                "Staged strategies: semi-closed nursery, then grow-out, by grow-out cage and transfer weight. "
                "Levelised production cost minus conventional (NOK per kg gutted), median across cycles with "
                "the 10th and 90th percentiles.",
                "tab:res-staged", [r"Grow-out & Transfer at 1 kg & Transfer at 2 kg \\"], body, "lcc")


def sensitivity_table(data):
    sens = pd.read_csv(RUNS / "sensitivity.csv")
    sens = sens[sens.key.isin(data.key)]
    def row(name, values, ids=ALTERNATIVES):
        return f"{name} & " + " & ".join(f"{values[s].median():+.1f}" if s in ids else "" for s in ALTERNATIVES) + r" \\"
    body = [row("Base case", gaps(data))]
    body += [row(name, gaps(sens[sens.case_id.eq(case)])) for case, name in CASES.items()]
    removal = ROOT / "outputs/sensitivity/removal_rule.csv"
    if removal.exists():
        r = pd.read_csv(removal)
        r = r[r.key.isin(data.key)]
        for beta in (0.25, 1.0):
            wide = r[r.beta.eq(beta)].pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_gutted")
            ids = [s for s in ALTERNATIVES if s in wide]
            body.append(row(rf"Submerged keeps $R^{{{beta:g}}}$ of treatment weeks",
                            wide[ids].sub(wide["conventional"], axis=0), ids))
    write_table(OUT / "table_sensitivity.tex",
                "Sensitivity of the cost gap to conventional (NOK per kg gutted, median across cycles), one "
                "assumption at a time. The removal rule changes only strategies with submerged cages.",
                "tab:res-sensitivity", [r"Case & " + " & ".join(LABEL[s] for s in ALTERNATIVES) + r" \\"],
                body, "l" + "r" * len(ALTERNATIVES))


def budget_table(data):
    body = []
    for item, name in ITEMS.items():
        g = gaps(data, f"lcop_{item}")
        body.append(f"{name} & " + " & ".join(f"{g[s].median():+.2f}" for s in ALTERNATIVES) + r" \\")
    total = gaps(data)
    body += [r"\hline", "Total & " + " & ".join(f"{total[s].median():+.2f}" for s in ALTERNATIVES) + r" \\"]
    write_table(OUT / "table_budget.tex",
                "Partial budget against conventional production: median difference in levelised cost by item "
                "(NOK per kg gutted). Items equal per kilogram for all strategies (harvest, insurance, other "
                "operating costs) are omitted. Medians of items need not sum to the median total.",
                "tab:res-budget", [r"Item & " + " & ".join(LABEL[s] for s in ALTERNATIVES) + r" \\"],
                body, "l" + "r" * len(ALTERNATIVES))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = complete()
    cycles_table(data)
    main_table(data)
    staged_table(data)
    sensitivity_table(data)
    budget_table(data)
    rf.gap_by_cycle(data, OUT / "gap_by_cycle")
    rf.biological_differences(data, OUT / "biology_differences")
    rf.gap_against_burden(data, OUT / "gap_against_burden")
    # Example cycle: the cycle with the median conventional cost (also the break-even example)
    conv = data[data.scenario_id.eq("conventional")].set_index("key").lcop_nok_per_kg_gutted.sort_values()
    example = conv.index[len(conv) // 2]
    rf.example_cycle(pd.read_csv(RUNS / "cycles" / example / "weekly_results.csv"), OUT / "example_cycle")
    site_year = pd.read_csv(ROOT / "stage1/simple/site_year.csv")
    breakeven = ROOT / "outputs/breakeven/breakeven_summary.csv"
    if breakeven.exists():
        recent = site_year[site_year.conventional & site_year.year.ge(2024) & site_year.weeks_with_fish.ge(26)]
        rf.breakeven_against_sites(pd.read_csv(breakeven), recent.treat_weeks / recent.weeks_with_fish * 52,
                                   OUT / "breakeven_sites")
    rf.map_of_cycles(data, site_year.groupby("site_nr")[["lat", "lon"]].mean(), OUT / "map_submerged_gap")
    print(f"Example cycle: {example}; cycles: {data.key.nunique()}")
    print(gaps(data).describe().round(2).to_string())
