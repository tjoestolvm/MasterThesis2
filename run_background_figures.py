"""
Background figures for Chapter 2 (Norwegian salmon farming), built from public data.

Figure: production cost per kg of salmon by component, and the salmon price, 2008-2024,
in 2024 NOK (CPI-adjusted). Source: Fiskeridirektoratet, profitability survey for salmon
and rainbow trout (lon-mat11-kostnad-pr-kg.xlsx, lon-mat02-helelandet.xlsx, updated
13.11.2025); SSB table 08981 (CPI, annual average). Per kg produced fish, round weight.

Writes:
    outputs/figures/background/cost_development.pdf|png
    outputs/figures/background/cost_development.csv   (the plotted numbers)
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "fiskeridir_profitability"
OUT = ROOT / "outputs" / "figures" / "background"
BASE_YEAR = 2024

# Cost items in the survey, grouped for the figure. Depreciation is grouped with other
# operating costs because leased equipment moved between the two items from 2023.
GROUPS = {
    "Feed": ["Fôrkostnad pr. kg"],
    "Smolt": ["Smoltkostnad pr. kg"],
    "Labour": ["Lønnskostnad pr. kg"],
    "Harvest and freight": ["Slaktekostnad inkl. fraktkostnad pr. kg"],
    "Other": ["Annen driftskostnad pr. kg", "Avskrivninger pr. kg", "Forsikringskostnad pr. kg",
              "Netto finanskostnad pr. kg"],
}
COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]  # validated, light mode
SURFACE, INK, MUTED = "#fcfcfb", "#0b0b0b", "#6b6a64"


def year_columns(row: pd.Series) -> dict[int, int]:
    """Map column index -> year from a header row such as 2008 ... '20232)'."""
    years = {}
    for j, v in row.items():
        s = str(v).split(".")[0][:4]
        if s.isdigit() and 2000 <= int(s) <= 2030:
            years[j] = int(s)
    return years


def series(sheet: pd.DataFrame, label: str, header_row: int) -> pd.Series:
    cols = year_columns(sheet.iloc[header_row])
    row = sheet[sheet[0].astype(str).str.strip() == label].iloc[0]
    return pd.Series({y: float(row[j]) for j, y in cols.items()}, name=label)


def load() -> pd.DataFrame:
    cost = pd.read_excel(RAW / "lon-mat11-kostnad-pr-kg.xlsx", sheet_name="Hele landet 2008-", header=None)
    whole = pd.read_excel(RAW / "lon-mat02-helelandet.xlsx", sheet_name="Hele landet 2008-", header=None)
    cpi = pd.read_csv(RAW / "ssb_08981_cpi_annual.csv", encoding="latin-1")
    cpi = pd.Series({int(c[-4:]): float(cpi[c].iloc[0]) for c in cpi.columns[1:]})
    d = pd.DataFrame({g: sum(series(cost, item, 10) for item in items) for g, items in GROUPS.items()})
    d["Total cost"] = series(cost, "Sum kostnad pr. kg", 10)
    d["Salmon price"] = series(whole, "Salgspris pr. kg solgt laks", 9)
    assert (d[list(GROUPS)].sum(axis=1) - d["Total cost"]).abs().max() < 0.01, "groups do not add up"
    real = d.mul(cpi[BASE_YEAR] / cpi.loc[d.index], axis=0)
    real.index.name = "year"
    return real


def figure(d: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    bottom = pd.Series(0.0, index=d.index)
    for g, colour in zip(GROUPS, COLOURS):
        ax.bar(d.index, d[g], bottom=bottom, width=0.72, color=colour, edgecolor=SURFACE,
               linewidth=0.8, label=g)
        mid = bottom.iloc[-1] + d[g].iloc[-1] / 2
        ax.text(d.index[-1] + 0.6, mid, g, va="center", ha="left", fontsize=7.5, color=INK)
        bottom += d[g]
    ax.plot(d.index, d["Salmon price"], color=INK, linewidth=1.6, marker="o", markersize=3.2,
            label="Salmon price")
    ax.text(d.index[-1] + 0.6, d["Salmon price"].iloc[-1] + 3, "Salmon price", va="center",
            ha="left", fontsize=7.5, color=INK, fontweight="bold")
    ax.set_xlim(d.index[0] - 0.7, d.index[-1] + 4.2)
    ax.set_xticks(range(d.index[0], d.index[-1] + 1, 2))
    ax.set_ylabel(f"NOK per kg, {BASE_YEAR} prices", fontsize=8.5, color=INK)
    ax.tick_params(labelsize=8, colors=MUTED, length=0)
    ax.yaxis.grid(True, color="#e4e3dd", linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.legend(loc="upper left", fontsize=7.5, frameon=False, ncol=3)
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ["pdf", "png"]:
        fig.savefig(OUT / f"cost_development.{ext}", facecolor=SURFACE)
    plt.close(fig)


def main() -> None:
    d = load()
    OUT.mkdir(parents=True, exist_ok=True)
    d.round(2).to_csv(OUT / "cost_development.csv")
    figure(d)
    first, last = d.index[0], d.index[-1]
    print(d[["Feed", "Total cost", "Salmon price"]].round(2).loc[[first, 2016, 2020, last]].to_string())
    print(f"Real total cost {first}->{last}: {d['Total cost'][last] / d['Total cost'][first] - 1:+.0%}")
    print(f"Wrote {OUT.relative_to(ROOT)}/cost_development.pdf|png|csv")


if __name__ == "__main__":
    main()
