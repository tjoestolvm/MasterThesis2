"""Validation figure: industry cost per kg against the modelled conventional cost, by harvest year.

The industry cost is the profitability survey (Fiskeridirektoratet, lon-mat11 and lon-mat02), grouped as
in Figure 2.1 (run_background_figures.py). The model is the mean levelised cost of the conventional
strategy over the compared cycles harvested in each year, without the licence charge (not in the survey),
repriced at that year's industry prices. All values in 2025 NOK (SSB table 08981, annual CPI).

Repricing for harvest year Y (the levelised cost is linear in each price, so the items scale exactly):
  feed       x feed price per kg feed ('Fôrpris pr. kg') Y / 2025
  smolt      x price per salmon smolt sold Y / 2025 (Nøkkeltall fra norsk havbruksnæring, Table 21, all sizes;
             the share above 250 g rose from 14% in 2021 to 24% in 2025, so the index overstates the rise a little)
  lice prevention: the cleaner-fish part (0.76 of 0.87 NOK/kg in the base model) x cleaner-fish purchase value
             per kg salmon and trout sold Y / 2022 (Nøkkeltall Tables 30 and 19; the base model uses 2022);
             the lice-skirt part (0.11) unchanged
  labour     x (labour cost per FTE / kg produced per FTE) Y / 2025
  harvest    = 'Slaktekostnad inkl. fraktkostnad pr. kg' Y
  insurance  = 'Forsikringskostnad pr. kg' Y
  other operating = 'Annet pr. kg' Y for 2021-22, held at 2022 for 2023-25 as in the base model (the 2023
             restructuring moved equipment rent into 'annet'), plus the production fee scaled by year
  capital, maintenance and energy, treatments, well-boat: unchanged (no yearly prices)

Writes results/simulation/figures/cost_vs_survey.pdf|png and results/simulation/cost_vs_survey.csv.
Run after run_all.py and run_background_figures.py.
"""
from pathlib import Path
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from run_all import RUNS, complete_cycles
from run_background_figures import BASE_YEAR, COLOURS, GROUPS, INK, MUTED, RAW, SURFACE, year_columns

OUT = ROOT / "results" / "simulation"
FEE_BASE = 0.965 / 1.125  # production fee in the base model's other operating cost, NOK per kg round (2025)
CLEANER_SHARE = 0.76 / 0.87  # cleaner-fish part of the base model's lice prevention (rest: lice skirts)
CLEANER_BASE_YEAR = 2022  # year of the cleaner-fish cost in the base model
FIXED = ["lcop_treatments", "lcop_well_boat", "lcop_infrastructure_capital", "lcop_infrastructure_operation"]


def series(sheet, label, header_row):
    """One survey row by year; years without a value ('..') are left out."""
    cols = year_columns(sheet.iloc[header_row])
    row = sheet[sheet[0].astype(str).str.strip() == label].iloc[0]
    return pd.to_numeric(pd.Series({y: row[j] for j, y in cols.items()}), errors="coerce").dropna()


def industry_prices():
    """Yearly survey inputs in 2025 NOK."""
    cost = pd.read_excel(RAW / "lon-mat11-kostnad-pr-kg.xlsx", sheet_name="Hele landet 2008-", header=None)
    whole = pd.read_excel(RAW / "lon-mat02-helelandet.xlsx", sheet_name="Hele landet 2008-", header=None)
    cpi = pd.read_csv(RAW / "ssb_08981_cpi_annual.csv", encoding="latin-1")
    cpi = pd.Series({int(c[-4:]): float(cpi[c].iloc[0]) for c in cpi.columns[1:]})
    real = lambda s: s * cpi[BASE_YEAR] / cpi.loc[s.index]  # noqa: E731
    labour_per_fte = series(whole, "Lønnskostnader", 9) / series(whole, "Antall årsverk", 9)
    key = pd.read_csv(RAW / "nokkeltall_2020_2025.csv", index_col="year")
    return pd.DataFrame({
        "feed_price": real(series(whole, "Fôrpris pr. kg", 9)),
        "smolt_price": real(key.smolt_price_salmon_nok_per_fish),
        "cleaner_per_kg": real(key.cleaner_fish_value_1000nok / key.sold_salmon_trout_t),
        "labour_per_kg": real(labour_per_fte) / series(whole, "Produksjon pr. årsverk", 9),
        "harvest": real(series(cost, "Slaktekostnad inkl. fraktkostnad pr. kg", 10)),
        "insurance": real(series(cost, "Forsikringskostnad pr. kg", 10)),
        "annet": real(series(cost, "Annet pr. kg", 10)),
        "production_fee": real(series(cost, "Produksjonsavgift2)", 10)),
    })


def model_costs(p):
    """(model at each year's prices, model at 2025 prices, cycles per year), by harvest year."""
    keys = {c["key"] for c in complete_cycles()}
    s = pd.read_csv(RUNS / "summary.csv", parse_dates=["harvest_date"])
    conv = s[s.key.isin(keys) & s.scenario_id.eq("conventional")]
    m = conv.groupby(conv.harvest_date.dt.year).mean(numeric_only=True)
    b = p.loc[BASE_YEAR]
    fixed = m[FIXED].sum(axis=1)
    years = m.index
    annet = pd.Series([p.annet[min(y, 2022)] for y in years], index=years)
    other_op = annet + FEE_BASE * p.production_fee[years] / b.production_fee + p.insurance[years]
    cleaner = p.cleaner_per_kg[years] / p.cleaner_per_kg[CLEANER_BASE_YEAR]
    prevention = m.lcop_lice_prevention * (CLEANER_SHARE * cleaner + 1 - CLEANER_SHARE)
    year_prices = pd.DataFrame({
        "Feed": m.lcop_feed * p.feed_price[years] / b.feed_price,
        "Smolt": m.lcop_smolts * p.smolt_price[years] / b.smolt_price,
        "Labour": m.lcop_labour * p.labour_per_kg[years] / b.labour_per_kg,
        "Harvest and freight": p.harvest[years],
        "Other": other_op + prevention + fixed})
    base_prices = pd.DataFrame({"Feed": m.lcop_feed, "Smolt": m.lcop_smolts, "Labour": m.lcop_labour,
                                "Harvest and freight": m.lcop_harvest,
                                "Other": m.lcop_other_operating + m.lcop_lice_prevention + fixed})
    return year_prices, base_prices, conv.groupby(conv.harvest_date.dt.year).size()


def figure(survey, model, n):
    plt.rcParams["hatch.color"] = SURFACE
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    years = list(survey.index)
    for frame, dx, hatch in ((survey, -0.2, None), (model, 0.2, "////")):
        bottom = pd.Series(0.0, index=years)
        for g, colour in zip(GROUPS, COLOURS):
            ax.bar([y + dx for y in years], frame[g], bottom=bottom, width=0.36, color=colour,
                   edgecolor=SURFACE, linewidth=0.8, hatch=hatch)
            bottom += frame[g]
        for y in years:
            ax.text(y + dx, bottom[y] + 0.8, f"{bottom[y]:.1f}", ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(years)
    ax.set_xticklabels([f"{y}\n({n[y]} cycles)" for y in years])
    ax.set_ylabel(f"NOK per kg round weight, {BASE_YEAR} prices", fontsize=8.5, color=INK)
    ax.tick_params(labelsize=8, colors=MUTED, length=0)
    ax.yaxis.grid(True, color="#e4e3dd", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.set_ylim(0, max(survey.sum(axis=1).max(), model.sum(axis=1).max()) * 1.18)
    handles = [Patch(color=c, label=g) for g, c in zip(GROUPS, COLOURS)]
    handles += [Patch(facecolor="#bdbcb5", label="Industry (left)"),
                Patch(facecolor="#bdbcb5", hatch="////", edgecolor=SURFACE, label="Model (right)")]
    ax.legend(handles=handles, loc="upper left", fontsize=7, frameon=False, ncol=4)
    fig.tight_layout()
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    for ext in ["pdf", "png"]:
        fig.savefig(OUT / "figures" / f"cost_vs_survey.{ext}", facecolor=SURFACE)
    plt.close(fig)


def main():
    p = industry_prices()
    print("Yearly industry inputs, 2025 NOK:")
    print(p.loc[2020:2025].round(2).to_string())
    model, model_base, n = model_costs(p)
    survey = pd.read_csv(ROOT / "results/background/cost_development.csv", index_col="year").loc[model.index, list(GROUPS)]
    totals = pd.DataFrame({"Industry": survey.sum(axis=1), "Model, year prices": model.sum(axis=1),
                           "Model, 2025 prices": model_base.sum(axis=1), "Cycles": n})
    table = pd.concat({"Industry": survey, "Model, year prices": model, "Model, 2025 prices": model_base,
                       "Total": totals}, axis=1)
    table.index.name = "harvest_year"
    table.round(2).to_csv(OUT / "cost_vs_survey.csv")
    figure(survey, model, n)
    print(totals.assign(diff=lambda t: (t["Model, year prices"] / t.Industry - 1).map("{:+.1%}".format)).round(2).to_string())
    print(f"Wrote {(OUT / 'figures').relative_to(ROOT)}/cost_vs_survey.pdf|png and "
          f"{OUT.relative_to(ROOT)}/cost_vs_survey.csv")


if __name__ == "__main__":
    main()
