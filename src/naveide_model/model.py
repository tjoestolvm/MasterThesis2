"""Compatibility API for the original stopping simulation and summary."""
from __future__ import annotations
import numpy as np
import pandas as pd
from aquaculture_model.config import ModelConfig, METHOD_RULES
from aquaculture_model.io import load_site_data, infer_cycle
from aquaculture_model.growth import tgc_weight_next
from aquaculture_model.mortality import baseline_weekly_mortality
from aquaculture_model.treatments import (
    treatment_events, aggregate_treatment_effect, _coverage_from_note,
    _method_rule, _split_pipe,
)
from aquaculture_model.constraints import validate_initial_conditions
from aquaculture_model.biology import run_simulation
from aquaculture_model.validation import detect_cycles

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
