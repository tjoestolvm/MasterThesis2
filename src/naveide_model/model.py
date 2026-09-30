from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ModelConfig:
    # Site / production setup
    locality_id: int = 11611
    cages: int = 8
    cage_volume_m3: float = 60_806.0
    max_fish_per_cage: int = 200_000
    max_density_kg_m3: float = 25.0
    site_mab_kg: float = 3_120_000.0

    # Stocking / harvest
    initial_weight_g: float = 150.0
    initial_fish: int = 690_000
    harvest_weight_g: float = 5_000.0

    # Growth
    tgc_base: float = 2.5
    temperature_cap_c: float = 14.0

    # Feed
    fcr: float = 1.25

    # Background mortality.
    # 10% is an explicit modelling assumption for mortality excluding
    # treatment and disease effects. It is calibrated over 78 weeks.
    baseline_cycle_mortality: float = 0.10
    mortality_reference_weeks: int = 78
    mortality_profile: str = "smooth_u"  # "smooth_u" or "constant"

    # Treatment assumptions. Days without feed are intentionally explicit
    # so they can be replaced by better method-specific evidence later.
    fasting_days_thermal: float = 4.0
    fasting_days_mechanical: float = 4.0
    fasting_days_freshwater: float = 4.0
    fasting_days_bath: float = 4.0

    # One-week post-treatment TGC reductions.
    delta_tgc_thermal: float = -0.415
    delta_tgc_mechanical: float = -0.395
    delta_tgc_freshwater: float = -0.365
    delta_tgc_bath: float = -0.365

    # Unknown "parts of site" treatment coverage.
    partial_site_coverage: float = 0.50

    # When several treatment records occur in one week and cage overlap is
    # unknown, use the largest covered fraction and the strongest penalty.
    overlap_policy: str = "max"

    # Treatment mortality intentionally disabled in v0.1; add later.
    treatment_mortality_rate: float = 0.0


METHOD_RULES = {
    "termisk": ("thermal", "fasting_days_thermal", "delta_tgc_thermal"),
    "mekanisk": ("mechanical", "fasting_days_mechanical", "delta_tgc_mechanical"),
    "ferskvann": ("freshwater", "fasting_days_freshwater", "delta_tgc_freshwater"),
    "badebehandling": ("bath", "fasting_days_bath", "delta_tgc_bath"),
}


def load_site_data(csv_path: str | Path, locality_id: int) -> pd.DataFrame:
    """Read the BarentsWatch-style semicolon-delimited site time series."""
    df = pd.read_csv(csv_path, sep=";", quotechar='"')
    df = df.loc[df["locality_id"] == locality_id].copy()
    if df.empty:
        raise ValueError(f"No rows found for locality_id={locality_id}")

    df["date"] = pd.to_datetime(df["week_label"], errors="coerce")
    df["temperature_celsius"] = pd.to_numeric(
        df["temperature_celsius"], errors="coerce"
    )
    df["temperature_observed"] = df["temperature_celsius"].notna()
    # Preserve the site-specific observed series and fill isolated missing weeks
    # by time interpolation. The observed/imputed flag remains available in output.
    # Prefer the informative row when the source contains duplicate week labels
    # (there are isolated blank duplicates in the supplied export).
    df["_row_information"] = df.notna().sum(axis=1)
    df = (
        df.sort_values(["date", "_row_information"], ascending=[True, False])
          .drop_duplicates(subset=["date"], keep="first")
          .drop(columns="_row_information")
          .sort_values("date")
          .reset_index(drop=True)
    )

    def _as_bool(value):
        if pd.isna(value):
            return None
        if isinstance(value, (bool, np.bool_)):
            return bool(value)
        text = str(value).strip().lower()
        if text == "true":
            return True
        if text == "false":
            return False
        return None

    df["is_fallow_clean"] = df["is_fallow"].map(_as_bool)
    df["temperature_celsius"] = df["temperature_celsius"].interpolate(
        method="linear", limit_direction="both"
    )
    df["intervention_count"] = pd.to_numeric(
        df["intervention_count"], errors="coerce"
    ).fillna(0).astype(int)
    return df


def infer_cycle(
    df: pd.DataFrame,
    start_date: str | pd.Timestamp,
    end_date: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Select the observed period used for a deterministic replay."""
    start = pd.Timestamp(start_date)
    out = df.loc[df["date"] >= start].copy()
    if end_date is not None:
        out = out.loc[out["date"] <= pd.Timestamp(end_date)]
    return out.reset_index(drop=True)


def _split_pipe(value: object) -> list[str]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    return [x.strip() for x in str(value).split("|") if x.strip()]


def _method_rule(method_text: str, cfg: ModelConfig) -> dict:
    low = method_text.lower()
    for key, (name, fast_attr, delta_attr) in METHOD_RULES.items():
        if key in low:
            return {
                "method": name,
                "fasting_days": float(getattr(cfg, fast_attr)),
                "delta_tgc": float(getattr(cfg, delta_attr)),
            }
    # Unknown method: keep record, but impose no biological effect in v0.1.
    return {"method": "other", "fasting_days": 0.0, "delta_tgc": 0.0}


def _coverage_from_note(note: str, cfg: ModelConfig) -> float:
    low = note.lower()
    if "hele lokaliteten" in low:
        return 1.0

    match = re.search(r"antall\s+merder\s*:\s*(\d+)", low)
    if match:
        n_cages = int(match.group(1))
        return float(np.clip(n_cages / cfg.cages, 0.0, 1.0))

    if "deler av lokaliteten" in low:
        return cfg.partial_site_coverage

    # Unknown scope: do not invent exposure.
    return 0.0


def treatment_events(row: pd.Series, cfg: ModelConfig) -> list[dict]:
    """Parse method/scope information into treatment events for one week."""
    methods = _split_pipe(row.get("intervention_methods"))
    notes = _split_pipe(row.get("intervention_notes"))
    count = int(row.get("intervention_count", 0) or 0)

    n = max(count, len(methods), len(notes))
    if n == 0:
        return []

    # Extend shorter fields rather than discarding reported interventions.
    methods = methods + [""] * (n - len(methods))
    notes = notes + [""] * (n - len(notes))

    events = []
    for method_text, note in zip(methods[:n], notes[:n]):
        rule = _method_rule(method_text, cfg)
        events.append(
            {
                **rule,
                "raw_method": method_text,
                "raw_note": note,
                "coverage": _coverage_from_note(note, cfg),
            }
        )
    return events


def aggregate_treatment_effect(events: Iterable[dict], cfg: ModelConfig) -> dict:
    """
    Collapse possibly overlapping events to a site-level weekly effect.

    v0.1 uses the 'max' policy because records do not always reveal whether
    two treatments in the same week concern the same cages. This avoids
    double-counting. An upper-bound/disjoint policy can be added later.
    """
    events = list(events)
    if not events:
        return {
            "coverage": 0.0,
            "fasting_days": 0.0,
            "post_delta_tgc": 0.0,
            "methods": "",
        }

    if cfg.overlap_policy != "max":
        raise NotImplementedError("Only overlap_policy='max' is implemented in v0.1")

    coverage = max(e["coverage"] for e in events)
    fasting_days = max(e["fasting_days"] for e in events)
    # Most negative value = strongest post-treatment growth penalty.
    post_delta_tgc = min(e["delta_tgc"] for e in events)
    methods = " | ".join(e["method"] for e in events)
    return {
        "coverage": coverage,
        "fasting_days": fasting_days,
        "post_delta_tgc": post_delta_tgc,
        "methods": methods,
    }


def baseline_weekly_mortality(
    week_index: int, cfg: ModelConfig, horizon_weeks: int | None = None
) -> float:
    """
    Return weekly background mortality probability.

    The total reference-horizon mortality is calibrated to
    cfg.baseline_cycle_mortality. 'smooth_u' is a transparent placeholder
    shape: elevated immediately after sea transfer, lower mid-cycle, then
    gradually increasing late in the cycle. Shape is NOT claimed to be a
    literature-estimated Naveide curve and should be sensitivity-tested.
    """
    H = int(horizon_weeks or cfg.mortality_reference_weeks)
    target_survival = 1.0 - cfg.baseline_cycle_mortality

    if cfg.mortality_profile == "constant":
        return 1.0 - target_survival ** (1.0 / H)

    if cfg.mortality_profile != "smooth_u":
        raise ValueError(f"Unknown mortality_profile={cfg.mortality_profile}")

    weeks = np.arange(H, dtype=float)
    # Dimensionless shape only. Early-transfer risk decays; late-cycle risk rises.
    shape = (
        0.65
        + 1.35 * np.exp(-weeks / 5.0)
        + 0.85 / (1.0 + np.exp(-(weeks - 60.0) / 7.0))
    )

    # Find scale s such that product(1 - s*shape) = target survival.
    lo, hi = 0.0, min(0.2 / shape.max(), 0.99 / shape.max())
    for _ in range(80):
        mid = (lo + hi) / 2.0
        survival = np.prod(1.0 - mid * shape)
        if survival > target_survival:
            lo = mid
        else:
            hi = mid
    scale = (lo + hi) / 2.0

    # Beyond reference horizon, use the end-of-horizon weekly hazard.
    idx = min(max(int(week_index), 0), H - 1)
    return float(scale * shape[idx])


def tgc_weight_next(
    weight_g: float, temperature_c: float, tgc: float, temperature_cap_c: float
) -> float:
    temp_eff = min(float(temperature_c), float(temperature_cap_c))
    return float(
        (weight_g ** (1.0 / 3.0) + tgc * temp_eff * 7.0 / 1000.0) ** 3
    )


def validate_initial_conditions(cfg: ModelConfig) -> None:
    fish_per_cage = cfg.initial_fish / cfg.cages
    if fish_per_cage > cfg.max_fish_per_cage:
        raise ValueError(
            f"Initial fish per cage ({fish_per_cage:,.0f}) exceeds "
            f"limit ({cfg.max_fish_per_cage:,})."
        )

    initial_biomass_kg = cfg.initial_fish * cfg.initial_weight_g / 1000.0
    initial_density = initial_biomass_kg / cfg.cages / cfg.cage_volume_m3
    if initial_density > cfg.max_density_kg_m3:
        raise ValueError("Initial cage density exceeds configured density limit.")
    if initial_biomass_kg > cfg.site_mab_kg:
        raise ValueError("Initial biomass exceeds site MAB.")


def run_simulation(data: pd.DataFrame, cfg: ModelConfig) -> pd.DataFrame:
    validate_initial_conditions(cfg)
    if data.empty:
        raise ValueError("Simulation data is empty.")

    weight_g = float(cfg.initial_weight_g)
    fish = float(cfg.initial_fish)
    post_effect_coverage = 0.0
    post_effect_delta_tgc = 0.0
    rows: list[dict] = []

    for t, (_, obs) in enumerate(data.iterrows()):
        temp = obs["temperature_celsius"]
        if pd.isna(temp):
            raise ValueError(f"Missing temperature at {obs['date']:%Y-%m-%d}")

        start_weight_g = weight_g
        start_fish = fish
        start_biomass_kg = start_fish * start_weight_g / 1000.0

        # Potential weekly growth with no operational disturbance.
        potential_next = tgc_weight_next(
            start_weight_g, temp, cfg.tgc_base, cfg.temperature_cap_c
        )
        potential_gain_g = potential_next - start_weight_g

        # Carry-over from treatments in the previous week.
        if post_effect_coverage > 0.0 and post_effect_delta_tgc < 0.0:
            post_tgc = max(0.0, cfg.tgc_base + post_effect_delta_tgc)
            post_next = tgc_weight_next(
                start_weight_g, temp, post_tgc, cfg.temperature_cap_c
            )
            post_gain_g = post_next - start_weight_g
            gain_after_post = (
                (1.0 - post_effect_coverage) * potential_gain_g
                + post_effect_coverage * post_gain_g
            )
        else:
            gain_after_post = potential_gain_g

        # Current-week treatment fasting effect.
        events = treatment_events(obs, cfg)
        treatment = aggregate_treatment_effect(events, cfg)
        fasting_retention = max(0.0, 1.0 - treatment["fasting_days"] / 7.0)
        growth_retention = (
            (1.0 - treatment["coverage"])
            + treatment["coverage"] * fasting_retention
        )
        actual_gain_g = gain_after_post * growth_retention
        weight_g = start_weight_g + actual_gain_g

        # Background mortality. Treatment mortality is left at zero in v0.1.
        base_mort = baseline_weekly_mortality(t, cfg)
        fish_after_base = start_fish * (1.0 - base_mort)
        treatment_mort = treatment["coverage"] * cfg.treatment_mortality_rate
        fish = fish_after_base * (1.0 - treatment_mort)

        biomass_kg = fish * weight_g / 1000.0
        biomass_growth_kg = start_fish * actual_gain_g / 1000.0
        feed_kg = max(0.0, cfg.fcr * biomass_growth_kg)

        fish_per_cage = fish / cfg.cages
        biomass_per_cage_kg = biomass_kg / cfg.cages
        density_kg_m3 = biomass_per_cage_kg / cfg.cage_volume_m3

        fish_count_ok = fish_per_cage <= cfg.max_fish_per_cage + 1e-9
        density_ok = density_kg_m3 <= cfg.max_density_kg_m3 + 1e-9
        mab_ok = biomass_kg <= cfg.site_mab_kg + 1e-9
        harvest_reached = weight_g >= cfg.harvest_weight_g

        rows.append(
            {
                "week_index": t,
                "date": obs["date"],
                "temperature_c": float(temp),
                "temperature_observed": bool(obs.get("temperature_observed", True)),
                "temperature_effective_c": min(float(temp), cfg.temperature_cap_c),
                "weight_start_g": start_weight_g,
                "potential_gain_g": potential_gain_g,
                "actual_gain_g": actual_gain_g,
                "weight_end_g": weight_g,
                "fish_start": start_fish,
                "baseline_mortality_rate": base_mort,
                "treatment_mortality_rate": treatment_mort,
                "fish_end": fish,
                "biomass_end_kg": biomass_kg,
                "biomass_end_t": biomass_kg / 1000.0,
                "biomass_growth_kg": biomass_growth_kg,
                "feed_kg": feed_kg,
                "fish_per_cage": fish_per_cage,
                "density_kg_m3": density_kg_m3,
                "treatment_count": len(events),
                "treatment_methods": treatment["methods"],
                "treatment_coverage": treatment["coverage"],
                "fasting_days": treatment["fasting_days"],
                "post_effect_from_previous_week_coverage": post_effect_coverage,
                "post_effect_from_previous_week_delta_tgc": post_effect_delta_tgc,
                "fish_count_ok": fish_count_ok,
                "density_ok": density_ok,
                "mab_ok": mab_ok,
                "harvest_reached": harvest_reached,
            }
        )

        # Current treatment affects next week's TGC.
        post_effect_coverage = treatment["coverage"]
        post_effect_delta_tgc = treatment["post_delta_tgc"]

        # Stop at first binding event. MAB is a hard constraint; 5 kg is harvest trigger.
        if not fish_count_ok or not density_ok or not mab_ok or harvest_reached:
            break

    result = pd.DataFrame(rows)
    if result.empty:
        raise RuntimeError("Simulation produced no rows.")
    return result


def detect_cycles(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect active production periods and the observed fallowing period that follows.

    A cycle is an uninterrupted run with is_fallow=False. A cycle is labelled
    complete when it is followed by at least one reported fallow week. The first
    run may be left-censored if the data begin while fish are already present;
    the final run may be right-censored if fallowing has not yet been reported.
    """
    x = df.sort_values("date").reset_index(drop=True).copy()
    states = x["is_fallow_clean"].tolist()
    records = []
    i = 0
    cycle_id = 0
    while i < len(x):
        state = states[i]
        if state is not False:
            i += 1
            continue
        start_i = i
        while i + 1 < len(x) and states[i + 1] is False:
            i += 1
        end_i = i
        cycle_id += 1

        fallow_start = pd.NaT
        fallow_end = pd.NaT
        j = end_i + 1
        if j < len(x) and states[j] is True:
            fallow_start = x.loc[j, "date"]
            while j + 1 < len(x) and states[j + 1] is True:
                j += 1
            fallow_end = x.loc[j, "date"] + pd.Timedelta(days=7)

        preceded_by_fallow = start_i > 0 and states[start_i - 1] is True
        followed_by_fallow = pd.notna(fallow_start)
        records.append({
            "cycle_id": cycle_id,
            "cycle_start": x.loc[start_i, "date"],
            "cycle_last_active_week": x.loc[end_i, "date"],
            "observed_fallow_start": fallow_start,
            "observed_fallow_end": fallow_end,
            "active_weeks_observed": end_i - start_i + 1,
            "preceded_by_fallow": preceded_by_fallow,
            "followed_by_fallow": followed_by_fallow,
            "complete_cycle": preceded_by_fallow and followed_by_fallow,
        })
        i += 1
    return pd.DataFrame(records)


def run_multiple_cycles(
    site_data: pd.DataFrame,
    cfg: ModelConfig,
    complete_only: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the same biological model independently for every detected cycle."""
    cycles = detect_cycles(site_data)
    if complete_only:
        cycles = cycles.loc[cycles["complete_cycle"]].copy()

    all_results = []
    summaries = []
    for _, c in cycles.iterrows():
        active = site_data.loc[
            (site_data["date"] >= c["cycle_start"])
            & (site_data["date"] <= c["cycle_last_active_week"])
        ].copy()
        result = run_simulation(active, cfg)
        result.insert(0, "cycle_id", int(c["cycle_id"]))
        all_results.append(result)

        last = result.iloc[-1]
        if bool(last["harvest_reached"]):
            stop_reason = "HARVEST_5KG"
        elif not bool(last["mab_ok"]):
            stop_reason = "MAB_BINDING"
        elif not bool(last["density_ok"]):
            stop_reason = "DENSITY_BINDING"
        elif not bool(last["fish_count_ok"]):
            stop_reason = "FISH_COUNT_BINDING"
        else:
            stop_reason = "OBSERVED_ACTIVE_PERIOD_END"

        fallow_start = c["observed_fallow_start"]
        timing_gap_weeks = np.nan
        if pd.notna(fallow_start):
            timing_gap_weeks = (fallow_start - last["date"]).days / 7.0

        summaries.append({
            **c.to_dict(),
            "model_stop_date": last["date"],
            "model_stop_reason": stop_reason,
            "model_weeks": len(result),
            "model_weight_kg": last["weight_end_g"] / 1000.0,
            "model_fish_remaining": last["fish_end"],
            "model_biomass_t": last["biomass_end_t"],
            "model_density_kg_m3": last["density_kg_m3"],
            "model_feed_t": result["feed_kg"].sum() / 1000.0,
            "treatment_weeks": int((result["treatment_count"] > 0).sum()),
            "weeks_model_stop_to_fallow": timing_gap_weeks,
        })

    result_df = pd.concat(all_results, ignore_index=True) if all_results else pd.DataFrame()
    return result_df, pd.DataFrame(summaries)
