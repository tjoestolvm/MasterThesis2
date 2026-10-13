"""Readable HTML report for the cycle-level economic comparison."""
from __future__ import annotations

from io import StringIO
from html import escape
from pathlib import Path

import pandas as pd


SCENARIO_NAMES = {
    "conventional_matched": "Åpen merd",
    "submerged": "Nedsenkbar merd",
    "semi_closed": "Semi-lukket",
    "semi_closed_to_open": "Semi-lukket → åpen",
    "semi_closed_to_open_700g": "Semi-lukket → åpen (700 g)",
    "semi_closed_to_open_1500g": "Semi-lukket → åpen (1 500 g)",
    "semi_closed_to_open_2000g": "Semi-lukket → åpen (2 000 g)",
    "semi_closed_to_submerged": "Semi-lukket → nedsenkbar",
    "semi_closed_to_submerged_700g": "Semi-lukket → nedsenkbar (700 g)",
    "semi_closed_to_submerged_1500g": "Semi-lukket → nedsenkbar (1 500 g)",
    "semi_closed_to_submerged_2000g": "Semi-lukket → nedsenkbar (2 000 g)",
}
SCENARIO_COLORS = {
    "conventional_matched": "#1479b8",
    "submerged": "#ef8a17",
    "semi_closed": "#2a9d62",
    "semi_closed_to_open": "#9a63b5",
    "semi_closed_to_open_700g": "#008c95",
    "semi_closed_to_open_1500g": "#cb7b12",
    "semi_closed_to_open_2000g": "#5363b1",
    "semi_closed_to_submerged": "#c34f73",
    "semi_closed_to_submerged_700g": "#0f8b8d",
    "semi_closed_to_submerged_1500g": "#d17b0f",
    "semi_closed_to_submerged_2000g": "#5965b3",
}


def _transfer_rows(group: pd.DataFrame) -> pd.DataFrame:
    if "transfer_occurred" not in group:
        return group.iloc[0:0]
    return group.loc[group["transfer_occurred"].fillna(False).astype(bool)]


def _scenario_linestyle(scenario_id: str) -> str:
    if scenario_id == "conventional_matched" or scenario_id.startswith("semi_closed_to_open"):
        return "--"
    return "-"


def _number(value: float, decimals: int = 0) -> str:
    if pd.isna(value):
        return "–"
    formatted = f"{value:,.{decimals}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", " ")


def _nok(value: float) -> str:
    return f"{_number(value)} kr"


def _date(value: object) -> str:
    timestamp = pd.to_datetime(value, errors="coerce")
    return "–" if pd.isna(timestamp) else timestamp.strftime("%d.%m.%Y")


def _duration(days: float, *, missing: str = "–") -> str:
    if pd.isna(days):
        return missing
    whole_days = int(days)
    years, remainder = divmod(whole_days, 365)
    months, remaining_days = divmod(remainder, 30)
    parts = []
    if years:
        parts.append(f"{years} år")
    if months:
        parts.append(f"{months} mnd.")
    if remaining_days or not parts:
        parts.append(f"{remaining_days} dager")
    return " ".join(parts)


def _production_time_rows(breakdown: pd.DataFrame) -> list[list[str]]:
    required = {
        "scenario_id",
        "production_days_to_last_harvest",
        "days_from_transfer_to_last_harvest",
    }
    missing = required.difference(breakdown.columns)
    if missing:
        raise ValueError(f"Economic breakdown is missing production-time columns: {sorted(missing)}")

    rows = []
    for row in breakdown.itertuples(index=False):
        scenario_id = row.scenario_id
        total_days = row.production_days_to_last_harvest
        if scenario_id.startswith("semi_closed_to_"):
            after_transfer_days = row.days_from_transfer_to_last_harvest
            if pd.notna(total_days) and pd.notna(after_transfer_days):
                first_phase_days = total_days - after_transfer_days
                if first_phase_days < 0:
                    raise ValueError(
                        f"Transfer duration exceeds total production duration for {scenario_id}"
                    )
            else:
                first_phase_days = float("nan")
            first_phase = _duration(first_phase_days, missing="Ikke ferdig")
            second_phase = _duration(after_transfer_days, missing="Ikke ferdig")
        else:
            first_phase = ""
            second_phase = ""

        rows.append([
            SCENARIO_NAMES.get(scenario_id, scenario_id),
            first_phase,
            second_phase,
            _duration(total_days, missing="Ikke ferdig slaktet"),
        ])
    return rows


def _cost_per_kg_rows(
    breakdown: pd.DataFrame,
    cost_columns: list[tuple[str, str]],
) -> list[list[str]]:
    required = {
        "scenario_id",
        "harvested_biomass_kg",
        "total_cost_kr",
        *(column for column, _ in cost_columns),
    }
    missing = required.difference(breakdown.columns)
    if missing:
        raise ValueError(f"Economic breakdown is missing cost-per-kg columns: {sorted(missing)}")

    rows = []
    for row in breakdown.itertuples(index=False):
        harvested_kg = row.harvested_biomass_kg

        def format_cost(value: float) -> str:
            if pd.isna(value) or pd.isna(harvested_kg) or harvested_kg <= 0:
                return "–"
            return f"{_number(value / harvested_kg, 2)} kr/kg"

        rows.append([
            SCENARIO_NAMES.get(row.scenario_id, row.scenario_id),
            *[format_cost(getattr(row, column)) for column, _ in cost_columns],
            format_cost(row.total_cost_kr),
        ])
    return rows


def _table(
    headers: list[str],
    rows: list[list[str]],
    *,
    class_name: str = "",
    row_sale_prices: list[str] | None = None,
) -> str:
    head = "".join(f"<th>{escape(header)}</th>" for header in headers)
    if row_sale_prices is not None and len(row_sale_prices) != len(rows):
        raise ValueError("Each table row must have exactly one sale-price value")
    body_rows = []
    for index, row in enumerate(rows):
        price_attribute = (
            f' data-sale-price="{escape(row_sale_prices[index], quote=True)}"'
            if row_sale_prices is not None
            else ""
        )
        cells = "".join(f"<td>{escape(str(value))}</td>" for value in row)
        body_rows.append(f"<tr{price_attribute}>{cells}</tr>")
    body = "\n".join(body_rows)
    return f'<div class="table-wrap"><table class="{class_name}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _growth_chart_svg(weekly: pd.DataFrame) -> str:
    """Plot weekly mean-weight growth and harvested biomass on a second axis."""
    required = {
        "scenario_id", "state_date", "weight_end_g", "harvested_biomass_kg",
    }
    missing = required.difference(weekly.columns)
    if missing:
        raise ValueError(f"Weekly results are missing growth-chart columns: {sorted(missing)}")
    if weekly.empty:
        raise ValueError("Growth chart requires weekly production results")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    data = weekly.copy()
    data["state_date"] = pd.to_datetime(data["state_date"], errors="raise")
    fig, weight_axis = plt.subplots(figsize=(13, 5.8), constrained_layout=True)
    harvest_axis = weight_axis.twinx()
    legend_handles = []
    has_transfers = False

    for scenario_id, group in data.groupby("scenario_id", sort=False):
        group = group.sort_values("state_date")
        color = SCENARIO_COLORS.get(scenario_id, "#526579")
        name = SCENARIO_NAMES.get(scenario_id, scenario_id)
        weight_axis.plot(
            group["state_date"],
            group["weight_end_g"] / 1000,
            color=color,
            linestyle=_scenario_linestyle(scenario_id),
            linewidth=2.2,
        )
        transfers = _transfer_rows(group)
        if not transfers.empty:
            has_transfers = True
            weight_axis.scatter(
                transfers["state_date"],
                transfers["weight_end_g"] / 1000,
                color=color,
                marker="x",
                linewidths=2.2,
                s=80,
                zorder=7,
            )
        harvests = group.loc[group["harvested_biomass_kg"].gt(0)]
        if not harvests.empty:
            harvest_axis.scatter(
                harvests["state_date"],
                harvests["harvested_biomass_kg"] / 1000,
                color=color,
                marker="^",
                edgecolor="white",
                linewidth=0.6,
                s=74,
                zorder=5,
            )
        legend_handles.append(
            Line2D(
                [0], [0],
                color=color,
                linestyle=_scenario_linestyle(scenario_id),
                linewidth=2.2,
                marker="^",
                markerfacecolor=color,
                markeredgecolor="white",
                markersize=8,
                label=f"{name} (vektlinje / slakt ▲)",
            )
        )

    if has_transfers:
        legend_handles.append(Line2D(
            [0], [0], color="#1d2939", marker="x", linestyle="None",
            markersize=8, markeredgewidth=2, label="Overføring",
        ))
    weight_axis.set_title("Vekst og slakt gjennom produksjonssyklusen", loc="left", fontsize=15, pad=14)
    weight_axis.set_xlabel("Dato")
    weight_axis.set_ylabel("Gjennomsnittlig fiskevekt (kg)")
    harvest_axis.set_ylabel("Slaktet biomasse per uke (tonn)")
    weight_axis.grid(axis="y", color="#dbe3ec", linewidth=0.8)
    weight_axis.set_axisbelow(True)
    weight_axis.legend(handles=legend_handles, loc="upper left", frameon=False, fontsize=9, ncol=2)
    weight_axis.tick_params(axis="x", rotation=30)
    fig.text(
        0.01,
        0.005,
        "Linje = gjennomsnittsvekt ved ukeslutt. Trekant = slaktehendelse; kryss = overføring. Høyre akse viser slaktet mengde.",
        fontsize=9,
        color="#526579",
    )

    buffer = StringIO()
    fig.savefig(buffer, format="svg", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    svg_document = buffer.getvalue()
    start = svg_document.find("<svg")
    end = svg_document.rfind("</svg>")
    if start < 0 or end < 0:
        raise RuntimeError("Matplotlib did not produce a valid SVG chart")
    return svg_document[start:end + len("</svg>")]


def _time_series_chart_svg(
    weekly: pd.DataFrame,
    *,
    value_column: str,
    title: str,
    ylabel: str,
    scale: float = 1.0,
    cumulative: bool = False,
    step: bool = False,
) -> str:
    required = {"scenario_id", "state_date", value_column}
    missing = required.difference(weekly.columns)
    if missing:
        raise ValueError(f"Weekly results are missing chart columns: {sorted(missing)}")
    if weekly.empty:
        raise ValueError(f"{title} chart requires weekly production results")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    columns = ["scenario_id", "state_date", value_column]
    if "transfer_occurred" in weekly:
        columns.append("transfer_occurred")
    data = weekly[columns].copy()
    data["state_date"] = pd.to_datetime(data["state_date"], errors="raise")
    data[value_column] = pd.to_numeric(data[value_column], errors="raise")
    if not data[value_column].map(pd.notna).all():
        raise ValueError(f"Weekly chart values for {value_column} must not be missing")
    data = data.sort_values(["scenario_id", "state_date"], kind="stable")
    if cumulative:
        data[value_column] = data.groupby("scenario_id", sort=False)[value_column].cumsum()

    fig, axis = plt.subplots(figsize=(13, 5.2), constrained_layout=True)
    has_transfers = False
    for scenario_id, group in data.groupby("scenario_id", sort=False):
        group = group.sort_values("state_date")
        color = SCENARIO_COLORS.get(scenario_id, "#526579")
        name = SCENARIO_NAMES.get(scenario_id, scenario_id)
        values = group[value_column] * scale
        linestyle = _scenario_linestyle(scenario_id)
        if step:
            axis.step(
                group["state_date"], values, where="post", color=color,
                linestyle=linestyle, linewidth=2.2, label=name,
            )
        else:
            axis.plot(
                group["state_date"], values, color=color,
                linestyle=linestyle, linewidth=2.2, label=name,
            )
        transfers = _transfer_rows(group)
        if not transfers.empty:
            has_transfers = True
            axis.scatter(
                transfers["state_date"],
                transfers[value_column] * scale,
                color=color,
                marker="x",
                linewidths=2.2,
                s=80,
                zorder=7,
            )

    axis.set_title(title, loc="left", fontsize=15, pad=14)
    axis.set_xlabel("Dato")
    axis.set_ylabel(ylabel)
    axis.grid(axis="y", color="#dbe3ec", linewidth=0.8)
    axis.set_axisbelow(True)
    if has_transfers:
        from matplotlib.lines import Line2D

        handles, labels = axis.get_legend_handles_labels()
        handles.append(Line2D(
            [0], [0], color="#1d2939", marker="x", linestyle="None",
            markersize=8, markeredgewidth=2, label="Overføring",
        ))
        labels.append("Overføring")
        axis.legend(handles=handles, labels=labels, loc="upper left", frameon=False, fontsize=9, ncol=2)
    else:
        axis.legend(loc="upper left", frameon=False, fontsize=9, ncol=2)
    axis.tick_params(axis="x", rotation=30)
    buffer = StringIO()
    fig.savefig(buffer, format="svg", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    svg_document = buffer.getvalue()
    start = svg_document.find("<svg")
    end = svg_document.rfind("</svg>")
    if start < 0 or end < 0:
        raise RuntimeError("Matplotlib did not produce a valid SVG chart")
    return svg_document[start:end + len("</svg>")]


def _mortality_chart_svg(weekly: pd.DataFrame) -> str:
    required = {"scenario_id", "state_date", "fish_start", "baseline_deaths", "treatment_deaths"}
    missing = required.difference(weekly.columns)
    if missing:
        raise ValueError(f"Weekly results are missing mortality-chart columns: {sorted(missing)}")
    if weekly.empty:
        raise ValueError("Mortality chart requires weekly production results")

    data = weekly.copy()
    data = data.sort_values(["scenario_id", "state_date"], kind="stable")
    data["weekly_deaths"] = data["baseline_deaths"] + data["treatment_deaths"]
    initial_fish = data.groupby("scenario_id", sort=False)["fish_start"].transform("first")
    if initial_fish.isna().any() or initial_fish.le(0).any():
        raise ValueError("Mortality chart requires a positive initial fish count per strategy")
    data["mortality_percent"] = (
        data.groupby("scenario_id", sort=False)["weekly_deaths"].cumsum()
        / initial_fish * 100
    )
    return _time_series_chart_svg(
        data,
        value_column="mortality_percent",
        title="Kumulativ dødelighet gjennom produksjonssyklusen",
        ylabel="Døde fisk (% av opprinnelig utsett)",
    )


def write_economic_report(
    breakdown: pd.DataFrame,
    comparison: pd.DataFrame,
    path: str | Path,
    weekly: pd.DataFrame,
) -> None:
    """Write a standalone, styled report explaining harvest and price cases."""
    if breakdown.empty or comparison.empty:
        raise ValueError("Cannot write an empty economic report")

    cycle_start = _date(breakdown.cycle_start_date.iloc[0])
    fallow_start = _date(breakdown.fallow_start_date.iloc[0])
    fallow_end = _date(breakdown.fallow_end_date.iloc[0])
    growth_chart = _growth_chart_svg(weekly)
    biomass_chart = _time_series_chart_svg(
        weekly,
        value_column="biomass_end_kg",
        title="Biomasse gjennom produksjonssyklusen",
        ylabel="Levende biomasse ved ukeslutt (tonn)",
        scale=1 / 1000,
    )
    treatment_chart = _time_series_chart_svg(
        weekly,
        value_column="treatment_count",
        title="Antall lusebehandlinger gjennom produksjonssyklusen",
        ylabel="Kumulative behandlingshendelser",
        cumulative=True,
        step=True,
    )
    mortality_chart = _mortality_chart_svg(weekly)
    prices = sorted(comparison.salmon_price_kr_per_kg.unique())
    selected_price = 80.0 if 80.0 in prices else float(prices[0])
    price_options = "\n".join(
        f'<option value="{escape(str(price), quote=True)}"'
        f'{" selected" if price == selected_price else ""}>'
        f'{_number(price, 2)} kr/kg</option>'
        for price in prices
    )
    primary_rows = []
    for row in comparison.itertuples(index=False):
        primary_rows.append([
            SCENARIO_NAMES.get(row.scenario_id, row.scenario_id),
            f"{_number(row.salmon_price_kr_per_kg, 2)} kr/kg",
            f"{_number(row.harvested_fish)} fisk",
            f"{_number(row.harvested_biomass_kg / 1000, 1)} tonn",
            _date(row.first_harvest_date),
            _date(row.last_harvest_date),
            _duration(row.production_days_to_last_harvest, missing="Ikke ferdig slaktet"),
            _duration(row.days_from_transfer_to_last_harvest),
            _nok(row.total_cost_kr),
            _nok(row.revenue_kr),
            _nok(row.profit_kr),
        ])

    production_time_rows = _production_time_rows(breakdown)

    cost_rows = []
    cost_columns = [
        ("smolt_cost_kr", "Smolt, kjøpt inn én gang (100 g)"),
        ("feed_cost_kr", "Fôr"),
        ("labor_cost_kr", "Lønn"),
        ("insurance_cost_kr", "Forsikring"),
        ("slaughter_and_freight_cost_kr", "Slakt og frakt"),
        ("other_operating_cost_kr", "Annen drift"),
        ("treatment_cost_kr", "Lusebehandling"),
        ("transfer_cost_kr", "Overføring av postsmolt"),
        ("semi_closed_operating_premium_kr", "Tillegg for semi-lukket fase"),
        ("allocated_capex_cost_kr", "Fordelt investering (capex)"),
    ]
    for row in breakdown.itertuples(index=False):
        cost_rows.append([
            SCENARIO_NAMES.get(row.scenario_id, row.scenario_id),
            *[_nok(getattr(row, column)) for column, _ in cost_columns],
            _nok(row.total_cost_kr),
        ])
    cost_per_kg_rows = _cost_per_kg_rows(breakdown, cost_columns)

    submerged_rows = breakdown.loc[breakdown.scenario_id.eq("semi_closed_to_submerged")]
    site_note = ""
    if not submerged_rows.empty:
        required_depth = submerged_rows.minimum_site_depth_m.iloc[0]
        if pd.notna(required_depth):
            site_note = (
                f"<li>Semi-lukket → nedsenkbar forutsetter minst "
                f"{_number(required_depth)} m lokalitetsdybde. Dette er en "
                "modellforutsetning, og lokalitetens faktiske dybde er ikke "
                "verifisert.</li>"
            )

    price_explanation = (
        "Pris er scenarioforutsetningen for salgspris per kg slaktet rundvekt. "
        "Inntekt = slaktet biomasse (kg) × pris (kr/kg). "
        "Profitt = inntekt − samlede kostnader, inkludert syklusfordelt capex."
    )
    html = f"""<!doctype html>
<html lang="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Økonomi – Naveide 2024-syklus</title>
<style>
body {{ font: 15px/1.5 Segoe UI, Arial, sans-serif; color:#1d2939; margin:32px auto; max-width:1500px; padding:0 24px; background:#f5f7fa; }}
h1,h2 {{ color:#12304a; }} h1 {{ margin-bottom:4px; }} .subtitle {{ color:#526579; margin-top:0; }}
.card {{ background:white; padding:20px 24px; border:1px solid #dbe3ec; border-radius:10px; margin:18px 0; }}
.facts {{ display:flex; flex-wrap:wrap; gap:12px; }} .fact {{ background:#f0f5fa; padding:12px 16px; border-radius:8px; min-width:190px; }}
.fact strong {{ display:block; color:#12304a; }} .table-wrap {{ overflow-x:auto; }}
label {{ display:flex; align-items:center; gap:12px; font-weight:600; }}
select {{ font:inherit; padding:9px 12px; border:1px solid #9aabba; border-radius:6px; background:white; color:#12304a; }}
table {{ border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; background:white; }}
th {{ background:#12304a; color:white; text-align:left; white-space:nowrap; }}
th,td {{ padding:10px 12px; border-bottom:1px solid #e4e9ef; }}
td:nth-last-child(-n+3) {{ text-align:right; white-space:nowrap; }}
tbody tr:nth-child(even) {{ background:#f7f9fb; }}
.primary tbody td:last-child {{ color:#087443; font-weight:700; }}
.note {{ color:#526579; }} .foot {{ font-size:13px; color:#526579; }}
.chart {{ width:100%; height:auto; display:block; }} .chart svg {{ width:100%; height:auto; }}
</style>
</head>
<body>
<h1>Økonomi for én produksjonssyklus</h1>
<p class="subtitle">Naveide, syklus 5 · alle beløp i 2024-kroner</p>
<section class="card">
<label for="sale-price">Velg salgspris:
<select id="sale-price" name="sale-price">
{price_options}
</select>
</label>
</section>
<section class="card facts">
<div class="fact"><strong>Produksjonsstart</strong>{cycle_start}</div>
<div class="fact"><strong>Brakklegging starter</strong>{fallow_start}</div>
<div class="fact"><strong>Brakklegging slutter</strong>{fallow_end}</div>
</section>
<section class="card">
<h2>Produksjonstid per strategi</h2>
<p class="note">For strategier med overføring vises tiden i semi-lukket fase før overføring og tiden etter overføring frem til siste slakt. Strategier uten faseskifte viser bare total produksjonstid. Brakklegging er ikke inkludert.</p>
{_table(["Strategi","Fase 1 (semi-lukket)","Fase 2 (etter overføring)","Total tid"], production_time_rows)}
</section>
<section class="card">
<h2>Vekst og slakt over tid</h2>
<p class="note">Grafen viser vektutviklingen for hver strategi. Stiplet linje betyr at strategien har en åpen fase. Trekantene viser ukene med slakt, og høyre akse viser hvor mange tonn som ble slaktet den uken. Prisvelgeren påvirker ikke biologisk vekst eller slaktetidspunkt.</p>
<div class="chart" role="img" aria-label="Linjegraf for fiskevekt og markører for slaktet biomasse over produksjonssyklusen">{growth_chart}</div>
</section>
<section class="card">
<h2>Biomasse over tid</h2>
<p class="note">Viser levende biomasse igjen ved ukeslutt. Stiplet linje betyr at strategien har en åpen fase. Biomassen går ned når fisk dør eller slaktes.</p>
<div class="chart" role="img" aria-label="Linjegraf som sammenligner levende biomasse over tid for strategiene">{biomass_chart}</div>
</section>
<section class="card">
<h2>Lusebehandlinger over tid</h2>
<p class="note">Kurvene viser akkumulert antall behandlingshendelser som inngår i hver strategis modellkjøring. Stiplet linje betyr at strategien har en åpen fase. Behandlingshistorikk og vurdering av luseindikasjon følger scenarioets oppgitte antakelser.</p>
<div class="chart" role="img" aria-label="Trappegraf som viser akkumulert antall lusebehandlinger for strategiene">{treatment_chart}</div>
</section>
<section class="card">
<h2>Dødelighet over tid</h2>
<p class="note">Viser akkumulert baseline- og behandlingsrelatert dødelighet som andel av opprinnelig utsett. Stiplet linje betyr at strategien har en åpen fase. Slaktet fisk regnes ikke som dødelighet.</p>
<div class="chart" role="img" aria-label="Linjegraf som viser kumulativ dødelighet for strategiene">{mortality_chart}</div>
</section>
<section class="card">
<h2>Økonomi ved <span id="selected-price-label">{_number(selected_price, 2)} kr/kg</span></h2>
<p class="note">Produksjonstid måles fra utsett ved produksjonsstart til siste slakt. Kolonnen «Overføring → siste slakt» viser sjøfasen etter postsmoltoverføring der det er relevant. Brakklegging er ikke med i produksjonstiden.</p>
<p class="note">{escape(price_explanation)}</p>
{_table(["Strategi","Salgspris","Antall slaktet","Slaktet biomasse","Første slakt","Siste slakt","Utsett → siste slakt","Overføring → siste slakt","Samlede kostnader","Inntekt","Profitt"], primary_rows, class_name="primary", row_sale_prices=[str(row) for row in comparison.salmon_price_kr_per_kg])}
</section>
<section class="card">
<h2>Kostnadene forklart</h2>
<p class="note">Smolt belastes én gang ved innkjøp. Overføringskostnad belastes én gang når overføringen skjer. Capex fordeles over den perioden anlegget brukes i syklusen.</p>
{_table(["Strategi",*[label for _, label in cost_columns],"Totale kostnader"], cost_rows)}
</section>
<section class="card">
<h2>Kostnad per kg slaktet fisk</h2>
<p class="note">Viser de samme kostnadspostene som tabellen over, fordelt på slaktet rundvekt. Kostnader som påløper én gang, fordeles dermed over antall kilo som er slaktet. «–» betyr at strategien ikke har slaktet biomasse å fordele kostnaden på.</p>
{_table(["Strategi",*[label for _, label in cost_columns],"Totale kostnader per kg"], cost_per_kg_rows)}
</section>
<section class="card foot">
<strong>Les dette før sammenligning:</strong>
<ul>
<li>Prisene er scenarier, ikke en prognose. Høyere pris endrer inntekten, men ikke kostnadene.</li>
<li>Antall slaktet er forventet antall fisk fra den biologiske modellen; det kan derfor være desimaltall før avrunding.</li>
<li>Slaktet mengde er levende rundvekt. Inntekt beregnes som denne mengden ganger valgt pris.</li>
<li>Produksjonstiden slutter ved siste slakt, ikke ved brakklegging. Brakkleggingsperioden er vist separat. For staged-strategien vises både tid fra utsett og tid fra overføring.</li>
{site_note}
<li>Økonomien er en modellberegning basert på oppgitte priser og antakelser; den er ikke et regnskap.</li>
</ul>
</section>
<script>
const salePriceSelect = document.getElementById("sale-price");
const selectedPriceLabel = document.getElementById("selected-price-label");
const priceRows = document.querySelectorAll("tr[data-sale-price]");
function showSelectedSalePrice() {{
  const selectedPrice = salePriceSelect.value;
  for (const row of priceRows) {{
    row.hidden = row.dataset.salePrice !== selectedPrice;
  }}
  selectedPriceLabel.textContent = `${{Number(selectedPrice).toLocaleString("nb-NO")}} kr/kg`;
}}
salePriceSelect.addEventListener("change", showSelectedSalePrice);
showSelectedSalePrice();
</script>
</body>
</html>
"""
    Path(path).write_text(html, encoding="utf-8")
