"""Collect completed site/cycle comparisons into one cross-site table and figure.

Reads only existing outputs under outputs/comparisons/<site>/cycle_<N>/. A cycle is
included only if every strategy reached harvest, so all rows are matched comparisons.
Sites are ordered south to north by production area (PO) from the Lusedata export.
"""
import json
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from scenarios.figures import STYLE, STRATEGIES as ALL_STRATEGIES, WIDTH, INK, MUTED

# The thesis tables compare the four core strategies only.
STRATEGIES = {k: ALL_STRATEGIES[k] for k in ("conventional_matched", "submerged", "semi_closed", "semi_closed_to_open")}

RUNS = ROOT / "outputs/comparisons"
OUT = RUNS / "cross_site"


def production_area(lusedata):
    code = pd.read_csv(ROOT / lusedata, sep=";", usecols=["production_area_code"], nrows=50,
                       encoding="utf-8-sig").production_area_code.dropna()
    return int(code.iloc[0])


def collect():
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    rows, excluded = [], []
    for key, entry in sites.items():
        for run in sorted((RUNS / key).glob("cycle_*")):
            bio, eco = run / "comparison_summary.csv", run / "economics/cost_summary.csv"
            if not (bio.exists() and eco.exists()):
                continue
            b = pd.read_csv(bio).set_index("scenario_id")
            e = pd.read_csv(eco).set_index("scenario_id")
            cycle = int(run.name.split("_")[1])
            if not b.policy_status.eq("harvested").all():
                excluded.append(dict(site=entry["name"], cycle=cycle,
                                     reason="not every strategy reached harvest within the input period"))
                continue
            stocked, fallowed = cycle_dates(entry, cycle)
            for sid in STRATEGIES:
                rows.append(dict(site_key=key, site=entry["name"], locality_id=entry["locality_id"],
                                 production_area=production_area(entry["lusedata"]), cycle=cycle,
                                 scenario_id=sid, days_to_harvest=b.at[sid, "days_to_final_harvest"],
                                 harvested_percent=b.at[sid, "harvested_percent"],
                                 harvested_live_biomass_t=b.at[sid, "harvested_live_biomass_t"],
                                 retained_treatment_weeks=b.at[sid, "retained_treatment_weeks"],
                                 retained_lice_share=b.at["submerged", "retained_lice_share"],
                                 eligible_lice_weeks=b.at["submerged", "eligible_lice_weeks"],
                                 stocked=stocked, observed_fallow=fallowed,
                                 lcop_nok_per_kg_gutted=e.at[sid, "lcop_nok_per_kg_gutted"],
                                 eav_mnok_per_year_at_100=e.at[sid, "eav_mnok_per_year_at_100"]))
    data = pd.DataFrame(rows).sort_values(["production_area", "site", "cycle"], kind="stable")
    return data, pd.DataFrame(excluded)


def figure(data, path):
    keys = data[["site", "production_area", "cycle"]].drop_duplicates()
    labels = [f"{r.site} (PO{r.production_area}), cycle {r.cycle}" for r in keys.itertuples()]
    offsets = dict(zip(STRATEGIES, [-.24, -.08, .08, .24]))
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(WIDTH, 0.42 * len(keys) + 1.2))
        for i, r in enumerate(keys.itertuples()):
            g = data[(data.site == r.site) & (data.cycle == r.cycle)].set_index("scenario_id")
            if i % 2 == 0:
                ax.axhspan(i - .5, i + .5, color="#f1f0ec", zorder=0)
            for sid, (label, color, _) in STRATEGIES.items():
                ax.plot(g.at[sid, "lcop_nok_per_kg_gutted"], i + offsets[sid], "o", color=color, ms=5.5,
                        mec="white", mew=.8, label=label if i == 0 else None, zorder=3)
        ax.set_yticks(range(len(keys)), labels)
        ax.set_ylim(len(keys) - .5, -.5)
        ax.set_xlabel("Levelised production cost (NOK per kg gutted)")
        ax.grid(axis="x", color="#e4e2dc", lw=.6)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.12 - .3 / len(keys)), ncol=4, frameon=False)
        fig.tight_layout()
        fig.savefig(path.with_suffix(".pdf"))
        fig.savefig(path.with_suffix(".png"), dpi=200)
        plt.close(fig)


ABBREV = {"conventional_matched": "C", "submerged": "Sub", "semi_closed": "SC", "semi_closed_to_open": r"SC$\to$O"}
KEY = ["production_area", "site", "cycle"]


def cycle_dates(entry, cycle):
    from aquaculture_model.io import load_site_data
    from aquaculture_model.validation import detect_cycles
    c = detect_cycles(load_site_data(ROOT / entry["lusedata"], entry["locality_id"]))
    c = c.loc[c.cycle_id.eq(cycle)].iloc[0]
    return c.cycle_start, c.observed_fallow_start


def write_table(path, caption, label, header, body, columns):
    lines = [r"\begin{table}[H]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
             r"\small", r"\setlength{\tabcolsep}{4pt}", rf"\begin{{tabular}}{{{columns}}}", r"\hline",
             *header, r"\hline", *body, r"\hline", r"\end{tabular}", r"\end{table}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sites_table(data, path):
    conv = data[data.scenario_id == "conventional_matched"].set_index(KEY)
    body = [f"{site} & {po} & {cycle} & {r.stocked:%b %Y} & {r.observed_fallow:%b %Y} & "
            f"{int(r.retained_treatment_weeks)} & {int(r.eligible_lice_weeks)} & {r.retained_lice_share:.2f} \\\\"
            for (po, site, cycle), r in conv.iterrows()]
    write_table(path, "Sites and production cycles analysed. Stocking and fallowing dates are the observed "
                "cycle boundaries in the lice reports. Treatment weeks are weeks with reported treatments under "
                "conventional production; eligible episodes are those that may be removed for closed or "
                "submerged production; $s$ is the share of eligible episodes kept for submerged cages.",
                "tab:res-sites",
                [r"Site & PO & Cycle & Stocked & Fallowed & Treatment & Eligible & $s$ \\",
                 r" & & & & & weeks & episodes & \\"], body, "llcccccc")


def paired_table(data, path, left, right, fmt, caption, label, titles):
    a = data.pivot_table(index=KEY, columns="scenario_id", values=left)
    b = data.pivot_table(index=KEY, columns="scenario_id", values=right)
    body = [f"{site} & {cycle} & " + " & ".join(fmt[0].format(a.loc[k, s]) for s in STRATEGIES) + " & "
            + " & ".join(fmt[1].format(b.loc[k, s]) for s in STRATEGIES) + r" \\"
            for k in a.index for (po, site, cycle) in [k]]
    names = " & ".join(ABBREV[s] for s in STRATEGIES)
    write_table(path, caption, label,
                [rf"& & \multicolumn{{4}}{{c}}{{{titles[0]}}} & \multicolumn{{4}}{{c}}{{{titles[1]}}} \\",
                 r"\cline{3-6}\cline{7-10}", rf"Site & Cycle & {names} & {names} \\"], body, "lc" + "r" * 8)


LEGEND = (r"C = conventional, Sub = submerged, SC = semi-closed, SC$\to$O = semi-closed nursery followed by "
          "open cages.")


def latex_tables(data):
    sites_table(data, OUT / "table_sites.tex")
    paired_table(data, OUT / "table_biology.tex", "days_to_harvest", "harvested_percent", ("{:.0f}", "{:.1f}"),
                 r"Days from stocking to harvest, and share of stocked fish harvested (\%), by strategy. " + LEGEND,
                 "tab:res-biology", ("Days to harvest", r"Fish harvested (\%)"))
    paired_table(data, OUT / "table_economics.tex", "lcop_nok_per_kg_gutted", "eav_mnok_per_year_at_100",
                 ("{:.1f}", "{:.1f}"),
                 "Levelised production cost (NOK per kg gutted) and equivalent annual value at a price of "
                 "100~NOK per kg gutted (MNOK per year), by strategy. " + LEGEND,
                 "tab:res-economics", ("LCOP (NOK/kg)", "EAV (MNOK/yr)"))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data, excluded = collect()
    data.to_csv(OUT / "cross_site_summary.csv", index=False)
    excluded.to_csv(OUT / "excluded_cycles.csv", index=False)
    figure(data, OUT / "lcop_by_site")
    latex_tables(data)
    print(data.pivot_table(index=["production_area", "site", "cycle"], columns="scenario_id",
                           values="lcop_nok_per_kg_gutted").round(1).to_string())
    print(excluded.to_string(index=False) if not excluded.empty else "No exclusions")
    print(f"Results: {OUT}")
