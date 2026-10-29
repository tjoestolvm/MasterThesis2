"""Summary tables and figure across all complete cycles (outputs/all_cycles, run_all.py).

A cycle is included only if every strategy reached harvest, so all rows are matched comparisons.
Writes to outputs/all_cycles/tables/:
  table_cycles.tex       cycles by production area: number, stocking months, temperature, treatment burden
  table_gaps.tex         cost gap to conventional by strategy: base, sensitivity cases, removal rule
  table_budget.tex       partial budget: median gap to conventional by cost item
  gap_by_cycle.pdf/png   one dot per cycle: cost gap to conventional by strategy
"""
from pathlib import Path
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from scenarios.figures import STYLE, STRATEGIES, WIDTH, INK, MUTED
from scenarios import results_figures as rf

RUNS = ROOT / "outputs/all_cycles"
OUT = RUNS / "tables"
ALTERNATIVES = ["submerged", "semi_closed", "semi_closed_to_open"]
LABEL = {"submerged": "Submerged", "semi_closed": "Semi-closed", "semi_closed_to_open": r"Semi-closed $\to$ open"}
ITEMS = {"feed": "Feed", "smolts": "Smolts", "treatments": "Treatments", "labour": "Labour",
         "infrastructure_capital": "Capital", "infrastructure_operation": "Maintenance and energy",
         "licence": "Licence (MTB)", "transfer": "Transfer", "lice_prevention": "Lice prevention"}
CASES = {"discount_4": "Discount rate 4\\%", "discount_10": "Discount rate 10\\%",
         "semi_closed_capex_low": "Semi-closed unit 52 MNOK", "semi_closed_capex_high": "Semi-closed unit 66.7 MNOK",
         "submerged_high": "Submerged extra 3.3 MNOK", "red_cut_accumulated": "Red-area cut 16.94\\% (PO3, PO4)"}


def complete():
    data = pd.read_csv(RUNS / "summary.csv", parse_dates=["stocked"])
    excluded = set(pd.read_csv(RUNS / "excluded.csv").key)
    return data[~data.key.isin(excluded)]


def gaps(frame, value="lcop_nok_per_kg_gutted", index="key"):
    wide = frame.pivot_table(index=index, columns="scenario_id", values=value)
    return wide[ALTERNATIVES].sub(wide["conventional_matched"], axis=0)


def write_table(path, caption, label, header, body, columns):
    lines = [r"\begin{table}[H]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}", r"\small",
             rf"\begin{{tabular}}{{{columns}}}", r"\hline", *header, r"\hline", *body, r"\hline",
             r"\end{tabular}", r"\end{table}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cycles_table(data):
    conv = data[data.scenario_id.eq("conventional_matched")].copy()
    conv["burden"] = conv.retained_treatment_weeks / conv.days_to_final_harvest * 365
    body = []
    for po, g in conv.groupby("production_area_code"):
        body.append(f"PO{po} & {len(g)} & {g.stocked.min():%b %Y}--{g.stocked.max():%b %Y} & "
                    f"{g.mean_temperature_c.mean():.1f} & {g.burden.median():.1f} \\\\")
    body.append(r"\hline")
    body.append(f"All & {len(conv)} & {conv.stocked.min():%b %Y}--{conv.stocked.max():%b %Y} & "
                f"{conv.mean_temperature_c.mean():.1f} & {conv.burden.median():.1f} \\\\")
    write_table(OUT / "table_cycles.tex",
                "Production cycles simulated, by production area: complete cycles at conventional sites stocked "
                "from January 2024, mean temperature at 1--15~m over the conventional cycle, and the median number "
                "of weeks with reported treatments per year under conventional production.",
                "tab:res-cycles", [r"Area & Cycles & Stocked & Temperature (\textdegree C) & Treatment weeks/yr \\"],
                body, "lcccc")


def gaps_table(data):
    def row(name, g):
        return (f"{name} & " + " & ".join(f"{g[s].median():+.1f} [{g[s].quantile(.1):+.1f}, {g[s].quantile(.9):+.1f}]"
                                          for s in ALTERNATIVES)
                + " & " + " & ".join(f"{100 * (g[s] < 0).mean():.0f}" for s in ALTERNATIVES) + r" \\")
    sens = pd.read_csv(RUNS / "sensitivity.csv")
    sens = sens[sens.key.isin(data.key)]
    body = [row("Base case", gaps(data))]
    for case, name in CASES.items():
        body.append(row(name, gaps(sens[sens.case_id.eq(case)])))
    removal = ROOT / "outputs/sensitivity/removal_rule.csv"
    if removal.exists():
        r = pd.read_csv(removal)
        r = r[r.key.isin(data.key)]
        for beta, name in ((0.25, r"Submerged keeps $R^{0.25}$"), (1.0, r"Submerged keeps $R^{1}$")):
            wide = r[r.beta.eq(beta)].pivot_table(index="key", columns="scenario_id", values="lcop_nok_per_kg_gutted")
            s = wide["submerged"] - wide["conventional_matched"]
            body.append(f"{name} & {s.median():+.1f} [{s.quantile(.1):+.1f}, {s.quantile(.9):+.1f}] & & & "
                        f"{100 * (s < 0).mean():.0f} & & \\\\")
    names = " & ".join(LABEL[s] for s in ALTERNATIVES)
    write_table(OUT / "table_gaps.tex",
                "Levelised production cost minus conventional (NOK per kg gutted): median across cycles with the "
                "10th and 90th percentiles, and the share of cycles where the strategy is cheaper than conventional (\\%).",
                "tab:res-gaps", [rf"& \multicolumn{{3}}{{c}}{{Gap to conventional}} & \multicolumn{{3}}{{c}}{{Cheaper (\%)}} \\",
                                 r"\cline{2-4}\cline{5-7}", rf"Case & {names} & {names} \\"], body, "lcccccc")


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
                "tab:res-budget", [r"Item & " + " & ".join(LABEL[s] for s in ALTERNATIVES) + r" \\"], body, "lrrr")


def figure(data, path):
    g = gaps(data)
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
        for i, s in enumerate(ALTERNATIVES):
            label, color, _ = STRATEGIES[s]
            y = i + (pd.Series(range(len(g))) % 7 - 3) * 0.05
            ax.plot(g[s].to_numpy(), y.to_numpy(), "o", color=color, ms=3.5, alpha=.75, mec="none")
            ax.plot([g[s].median()] * 2, [i - .3, i + .3], color=INK, lw=1.4)
        ax.axvline(0, color=MUTED, lw=.8, ls=":")
        ax.set_yticks(range(len(ALTERNATIVES)), [STRATEGIES[s][0] for s in ALTERNATIVES])
        ax.set_ylim(len(ALTERNATIVES) - .5, -.5)
        ax.set_xlabel("Cost minus conventional (NOK per kg gutted)")
        ax.grid(axis="x", color="#e4e2dc", lw=.6)
        fig.tight_layout()
        fig.savefig(path.with_suffix(".pdf"))
        fig.savefig(path.with_suffix(".png"), dpi=200)
        plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = complete()
    cycles_table(data)
    gaps_table(data)
    budget_table(data)
    figure(data, OUT / "gap_by_cycle")
    # Results figures (Chapter 6): example cycle = the cycle with the median conventional cost
    conv = data[data.scenario_id.eq("conventional_matched")].set_index("key").lcop_nok_per_kg_gutted.sort_values()
    example = conv.index[len(conv) // 2]
    rf.example_cycle(pd.read_csv(RUNS / "cycles" / example / "weekly_results.csv"), OUT / "example_cycle")
    rf.biological_differences(data, OUT / "biology_differences")
    rf.gap_against_burden(data, OUT / "gap_against_burden")
    site_year = pd.read_csv(ROOT / "stage1/simple/site_year.csv")
    recent = site_year[site_year.conventional & site_year.year.ge(2024) & site_year.weeks_with_fish.ge(26)]
    rf.breakeven_against_sites(pd.read_csv(ROOT / "outputs/breakeven/breakeven_summary.csv"),
                               recent.treat_weeks / recent.weeks_with_fish * 52, OUT / "breakeven_sites")
    rf.map_of_cycles(data, site_year.groupby("site_nr")[["lat", "lon"]].mean(), OUT / "map_submerged_gap")
    print(f"Example cycle: {example}")
    print(gaps(data).describe().round(2).to_string())
    print(f"Results: {OUT}")
