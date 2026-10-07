"""Cycle-level cost and revenue calculations over operational biology results."""
from __future__ import annotations

from dataclasses import dataclass, replace
import math

import pandas as pd

from aquaculture_model.config import ModelConfig
from aquaculture_model.treatments import _coverage_from_note, treatment_events


@dataclass(frozen=True)
class EconomicsConfig:
    target_fallow_start_year: int = 2024
    smolt_purchase_weight_g: float = 100.0
    smolt_cost_per_fish_kr: float = 25.01
    feed_cost_per_kg_kr: float = 19.73
    labor_cost_per_kg_kr: float = 3.72
    insurance_cost_per_kg_kr: float = 0.26
    slaughter_and_freight_cost_per_kg_kr: float = 4.67
    other_operating_cost_per_kg_kr: float = 20.22
    treatment_cost_per_cage_kr: float = 100_000.0
    transfer_cost_per_event_kr: float = 100_000.0
    semi_closed_operating_premium_per_kg_kr: float = 1.0
    capex_lifetime_years: float = 30.0
    capex_per_cage_kr: dict[str, float] | None = None
    salmon_prices_per_kg_kr: tuple[float, ...] = (75.0, 100.0, 125.0)

    def __post_init__(self) -> None:
        if not isinstance(self.target_fallow_start_year, int) or self.target_fallow_start_year < 1900:
            raise ValueError("Target fallow-start year must be a valid year")
        nonnegative = (
            self.smolt_purchase_weight_g,
            self.smolt_cost_per_fish_kr,
            self.feed_cost_per_kg_kr,
            self.labor_cost_per_kg_kr,
            self.insurance_cost_per_kg_kr,
            self.slaughter_and_freight_cost_per_kg_kr,
            self.other_operating_cost_per_kg_kr,
            self.treatment_cost_per_cage_kr,
            self.transfer_cost_per_event_kr,
            self.semi_closed_operating_premium_per_kg_kr,
        )
        if not all(math.isfinite(value) and value >= 0 for value in nonnegative):
            raise ValueError("Economic rates and costs must be finite and nonnegative")
        if not math.isfinite(self.capex_lifetime_years) or self.capex_lifetime_years <= 0:
            raise ValueError("Capex lifetime must be finite and positive")
        if not self.salmon_prices_per_kg_kr or not all(
            math.isfinite(value) and value > 0 for value in self.salmon_prices_per_kg_kr
        ):
            raise ValueError("Salmon prices must be a nonempty sequence of positive finite values")
        capex = self.capex_per_cage_kr
        if capex is not None and (
            set(capex) != {"conventional", "submerged", "semi_closed"}
            or not all(math.isfinite(value) and value >= 0 for value in capex.values())
        ):
            raise ValueError("Capex must define nonnegative costs for all three technologies")

    @classmethod
    def from_mapping(cls, values: dict) -> EconomicsConfig:
        parsed = dict(values)
        if "salmon_prices_per_kg_kr" in parsed:
            parsed["salmon_prices_per_kg_kr"] = tuple(parsed["salmon_prices_per_kg_kr"])
        return cls(**parsed)

    def capex_rates(self) -> dict[str, float]:
        return self.capex_per_cage_kr or {
            "conventional": 3_000_000.0,
            "submerged": 10_000_000.0,
            "semi_closed": 60_000_000.0,
        }


def _treatment_cage_equivalents(
    source_cycle: pd.DataFrame,
    weekly: pd.DataFrame,
    audit: pd.DataFrame,
    scenario_id: str,
    cycle_id: int,
    biological_config: ModelConfig,
) -> float:
    removed_dates: set[pd.Timestamp] = set()
    removed_stage_dates: set[tuple[pd.Timestamp, str]] = set()
    if not audit.empty:
        relevant = audit.loc[
            audit.scenario_id.eq(scenario_id)
            & audit.cycle_id.eq(cycle_id)
            & audit.eligible.astype(bool)
            & ~audit.retained.astype(bool)
        ]
        if "stage" in relevant:
            removed_stage_dates = {
                (pd.Timestamp(row.date), row.stage)
                for row in relevant.itertuples(index=False)
            }
        else:
            removed_dates = set(pd.to_datetime(relevant.date))

    total = 0.0
    weekly_dates = weekly.copy()
    weekly_dates["date"] = pd.to_datetime(weekly_dates["date"])
    for row in source_cycle.itertuples(index=False):
        date = pd.Timestamp(row.date)
        if date in removed_dates:
            continue
        source = source_cycle.loc[source_cycle.date.eq(date)].iloc[0]
        events = treatment_events(source, biological_config)
        if not events:
            continue
        matching_week = weekly_dates.loc[weekly_dates.date.eq(date)]
        if matching_week.empty:
            continue
        active_week = matching_week.iloc[0]
        if (date in removed_dates or
                ("stage" in active_week and (date, active_week.stage) in removed_stage_dates)):
            continue
        stage_cages = active_week.get("stage_cages", biological_config.cages)
        cage_count = float(
            biological_config.cages if pd.isna(stage_cages) else stage_cages
        )
        if not math.isfinite(cage_count) or cage_count <= 0:
            raise ValueError(f"Invalid active cage count for treatment on {date:%Y-%m-%d}")
        treatment_config = replace(biological_config, cages=int(cage_count))
        for event in events:
            coverage = _coverage_from_note(event["raw_note"], treatment_config)
            if coverage <= 0:
                raise ValueError(
                    f"Cannot price treatment with unknown cage coverage on {date:%Y-%m-%d}: "
                    f"{event['raw_note']!r}"
                )
            total += coverage * cage_count
    return total


def _capital_costs(
    scenario_id: str,
    scenario_weekly: pd.DataFrame,
    scenario_summary: pd.Series,
    cycle_start: pd.Timestamp,
    fallow_end: pd.Timestamp,
    config: EconomicsConfig,
) -> dict[str, float]:
    rates = config.capex_rates()
    annual_days = 365.25
    if scenario_id.startswith("semi_closed_to_"):
        transfer_date = pd.to_datetime(scenario_summary.get("transfer_date"), errors="coerce")
        if pd.isna(transfer_date):
            semi_days = max(0, (fallow_end - cycle_start).days)
            growout_days = 0
        else:
            semi_days = max(0, (transfer_date - cycle_start).days)
            growout_days = max(0, (fallow_end - transfer_date).days)
        nursery_cages = float(scenario_weekly.loc[scenario_weekly.stage.eq("nursery"), "stage_cages"].iloc[0])
        growout_rows = scenario_weekly.loc[scenario_weekly.stage.eq("growout"), "stage_cages"]
        growout_cages = float(
            growout_rows.iloc[0] if not growout_rows.empty else scenario_summary.get("growout_cages", 0.0)
        )
        growout_technology = str(scenario_summary.get("growout_technology", "conventional"))
        if growout_technology not in {"conventional", "submerged"}:
            raise ValueError(f"Unsupported staged grow-out technology: {growout_technology}")
        semi_investment = rates["semi_closed"] * nursery_cages
        growout_investment = rates[growout_technology] * growout_cages
        return {
            "semi_closed_investment_kr": semi_investment,
            "semi_closed_capex_days": float(semi_days),
            "semi_closed_capex_cost_kr": semi_investment * semi_days / (annual_days * config.capex_lifetime_years),
            "growout_investment_kr": growout_investment,
            "growout_technology": growout_technology,
            "growout_capex_days": float(growout_days),
            "growout_capex_cost_kr": growout_investment * growout_days / (annual_days * config.capex_lifetime_years),
            "capex_investment_kr": semi_investment + growout_investment,
        }

    technology = {
        "conventional_matched": "conventional",
        "submerged": "submerged",
        "semi_closed": "semi_closed",
    }.get(scenario_id)
    if technology is None:
        raise ValueError(f"Unsupported economic scenario: {scenario_id}")
    cages = float(scenario_summary["cages"])
    days = max(0, (fallow_end - cycle_start).days)
    investment = rates[technology] * cages
    return {
        f"{technology}_investment_kr": investment,
        f"{technology}_capex_days": float(days),
        f"{technology}_capex_cost_kr": investment * days / (annual_days * config.capex_lifetime_years),
        "capex_investment_kr": investment,
    }


def _semi_closed_production_kg(scenario_id: str, scenario_weekly: pd.DataFrame) -> float:
    """Return biomass growth produced while fish occupy a semi-closed system."""
    if scenario_id == "semi_closed":
        return float(scenario_weekly["biomass_growth_kg"].sum())
    if scenario_id.startswith("semi_closed_to_") and "stage" in scenario_weekly:
        nursery = scenario_weekly.loc[scenario_weekly.stage.eq("nursery")]
        return float(nursery["biomass_growth_kg"].sum())
    return 0.0


def calculate_economic_comparison(
    weekly: pd.DataFrame,
    operational_summary: pd.DataFrame,
    audit: pd.DataFrame,
    transfer_events: pd.DataFrame,
    source_cycle: pd.DataFrame,
    cycle_id: int,
    cycle_start: pd.Timestamp,
    fallow_end: pd.Timestamp,
    biological_config: ModelConfig,
    economics_config: EconomicsConfig,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return one cost row and price-sensitivity rows for a selected cycle."""
    if weekly.empty or operational_summary.empty:
        raise ValueError("Economic evaluation requires operational results")
    if cycle_start >= fallow_end:
        raise ValueError("Cycle end must be after its start")

    breakdowns = []
    for scenario_id, scenario_weekly in weekly.groupby("scenario_id", sort=False):
        scenario_summary_rows = operational_summary.loc[
            operational_summary.scenario_id.eq(scenario_id)
            & operational_summary.cycle_id.eq(cycle_id)
        ]
        if len(scenario_summary_rows) != 1:
            raise ValueError(f"Expected one operational summary for {scenario_id}, found {len(scenario_summary_rows)}")
        summary = scenario_summary_rows.iloc[0]
        harvested_kg = float(scenario_weekly.harvested_biomass_kg.sum())
        feed_kg = float(scenario_weekly.feed_kg.sum())
        if not all(math.isfinite(value) and value >= 0 for value in (harvested_kg, feed_kg)):
            raise ValueError(f"Invalid biological quantities for {scenario_id}")

        treatment_cages = _treatment_cage_equivalents(
            source_cycle, scenario_weekly, audit, scenario_id, cycle_id, biological_config
        )
        treatment_cost = treatment_cages * economics_config.treatment_cost_per_cage_kr
        transfer_count = 0
        if not transfer_events.empty:
            transfer_count = int(
                transfer_events.scenario_id.eq(scenario_id)
                .mul(transfer_events.cycle_id.eq(cycle_id))
                .mul(transfer_events.status.eq("transferred"))
                .sum()
            )
        transfer_cost = transfer_count * economics_config.transfer_cost_per_event_kr
        semi_growth_kg = _semi_closed_production_kg(scenario_id, scenario_weekly)
        semi_premium = semi_growth_kg * economics_config.semi_closed_operating_premium_per_kg_kr
        variable_kg_cost = (
            economics_config.labor_cost_per_kg_kr
            + economics_config.insurance_cost_per_kg_kr
            + economics_config.slaughter_and_freight_cost_per_kg_kr
            + economics_config.other_operating_cost_per_kg_kr
        ) * harvested_kg
        capex = _capital_costs(
            scenario_id,
            scenario_weekly,
            summary,
            pd.Timestamp(cycle_start),
            pd.Timestamp(fallow_end),
            economics_config,
        )
        smolt_cost = biological_config.initial_fish * economics_config.smolt_cost_per_fish_kr
        feed_cost = feed_kg * economics_config.feed_cost_per_kg_kr
        total_cost = smolt_cost + feed_cost + variable_kg_cost + treatment_cost + transfer_cost + semi_premium
        total_cost += sum(value for key, value in capex.items() if key.endswith("_capex_cost_kr"))
        breakdowns.append({
            "cycle_id": cycle_id,
            "scenario_id": scenario_id,
            "policy_status": summary.policy_status,
            "cycle_start_date": summary.observed_start_date,
            "first_harvest_date": summary.first_harvest_date,
            "last_harvest_date": summary.end_date if summary.policy_status == "harvested" else pd.NaT,
            "fallow_start_date": summary.observed_fallow_start,
            "fallow_end_date": fallow_end,
            "minimum_site_depth_m": summary.get("minimum_site_depth_m", float("nan")),
            "site_feasibility": summary.get("site_feasibility", ""),
            "production_days_to_last_harvest": (
                (pd.Timestamp(summary.end_date) - pd.Timestamp(summary.observed_start_date)).days
                if summary.policy_status == "harvested"
                else float("nan")
            ),
            "days_from_transfer_to_last_harvest": (
                (pd.Timestamp(summary.end_date) - pd.Timestamp(summary.transfer_date)).days
                if scenario_id.startswith("semi_closed_to_")
                and summary.policy_status == "harvested"
                and pd.notna(summary.transfer_date)
                else float("nan")
            ),
            "smolt_purchase_weight_g": economics_config.smolt_purchase_weight_g,
            "smolt_purchase_fish": biological_config.initial_fish,
            "smolt_cost_kr": smolt_cost,
            "feed_kg": feed_kg,
            "feed_cost_kr": feed_cost,
            "harvested_biomass_kg": harvested_kg,
            "labor_cost_kr": economics_config.labor_cost_per_kg_kr * harvested_kg,
            "insurance_cost_kr": economics_config.insurance_cost_per_kg_kr * harvested_kg,
            "slaughter_and_freight_cost_kr": economics_config.slaughter_and_freight_cost_per_kg_kr * harvested_kg,
            "other_operating_cost_kr": economics_config.other_operating_cost_per_kg_kr * harvested_kg,
            "treatment_cage_equivalents": treatment_cages,
            "treatment_cost_kr": treatment_cost,
            "transfer_event_count": transfer_count,
            "transfer_cost_kr": transfer_cost,
            "semi_closed_production_kg": semi_growth_kg,
            "semi_closed_operating_premium_kr": semi_premium,
            "allocated_capex_cost_kr": sum(
                value for key, value in capex.items() if key.endswith("_capex_cost_kr")
            ),
            **capex,
            "total_cost_kr": total_cost,
            "harvested_fish": float(scenario_weekly.harvested_fish.sum()),
            "remaining_biomass_kg": float(summary.remaining_biomass_kg),
        })

    breakdown = pd.DataFrame(breakdowns)
    price_rows = []
    for row in breakdown.to_dict("records"):
        for price in economics_config.salmon_prices_per_kg_kr:
            revenue = row["harvested_biomass_kg"] * price
            price_rows.append({
                **row,
                "salmon_price_kr_per_kg": price,
                "revenue_kr": revenue,
                "profit_kr": revenue - row["total_cost_kr"],
                "profit_per_harvested_kg_kr": (
                    (revenue - row["total_cost_kr"]) / row["harvested_biomass_kg"]
                    if row["harvested_biomass_kg"] > 0
                    else float("nan")
                ),
            })
    return breakdown, pd.DataFrame(price_rows)
