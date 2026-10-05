"""Audit locality exports and replay sites with explicitly supplied setups.

Biological parameters are shared. Infrastructure and stocking-count assumptions
must be supplied per site so Naveide's cages and MAB cannot silently leak into
another site's treatment coverage or constraint calculations.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ModelConfig
from .io import load_site_data
from .validation import detect_cycles, validate_cycles

REQUIRED_COLUMNS = {
    "locality_id", "week_label", "temperature_celsius", "is_fallow",
    "intervention_count", "intervention_methods", "intervention_notes",
}
SITE_FIELDS = {"cages", "cage_volume_m3", "initial_fish", "site_mab_kg"}


def discover_exports(data_dir: str | Path) -> dict[int, Path]:
    """Discover semicolon CSVs by contents, supporting multi-locality exports.

    Unrelated CSV files are ignored. Partial time-series schemas and overlapping
    exports fail explicitly rather than silently excluding/overwriting data.
    """
    found = {}
    for path in sorted(Path(data_dir).glob("*.csv")):
        header = pd.read_csv(path, sep=";", nrows=0)
        if "week_label" not in header and "temperature_celsius" not in header:
            continue
        missing = REQUIRED_COLUMNS - set(header.columns)
        if missing:
            raise ValueError(f"{path.name}: missing time-series columns {sorted(missing)}")
        ids = pd.read_csv(path, sep=";", usecols=["locality_id"])["locality_id"]
        numeric = pd.to_numeric(ids, errors="coerce")
        if numeric.isna().any() or (numeric <= 0).any() or (numeric % 1 != 0).any():
            raise ValueError(f"{path.name}: locality IDs must be positive integers")
        for locality_id in sorted(numeric.astype(int).unique()):
            locality_id = int(locality_id)
            if locality_id in found:
                raise ValueError(
                    f"Locality {locality_id} occurs in both {found[locality_id].name} "
                    f"and {path.name}; provide one complete export per locality."
                )
            found[locality_id] = path
    return found


def _longest_true_run(values) -> int:
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return longest


def audit_site(path: str | Path, locality_id: int):
    """Return cleaned input, site inventory and raw-temperature cycle diagnostics.

    Temperature statistics exclude imputed observations. Seven-day degree-day
    totals are approximations from weekly reports, not measured daily integrals.
    Diagnostic thresholds are descriptive bins, not new biological parameters.
    """
    raw = pd.read_csv(path, sep=";")
    raw = raw.loc[raw.locality_id.eq(locality_id)]
    raw_dates = pd.to_datetime(raw.week_label, errors="coerce")
    if raw_dates.isna().any():
        raise ValueError(f"Locality {locality_id}: invalid source week labels")
    site = load_site_data(path, locality_id)
    if np.isinf(site.temperature_celsius).any():
        raise ValueError(f"Locality {locality_id}: infinite temperature values")
    cycles = detect_cycles(site)
    active = site.is_fallow_clean.eq(False)
    observed = active & site.temperature_observed
    temperatures = site.loc[observed, "temperature_celsius"]
    gaps = site.date.diff().dt.total_seconds() / 86400
    metadata = {}
    for key in ["locality_name", "municipality", "county", "production_area", "main_company"]:
        values = site[key].dropna().astype(str).unique() if key in site else []
        metadata[key] = " | ".join(values)
    inventory = dict(
        locality_id=locality_id, source_file=Path(path).name, **metadata,
        first_week=site.date.min(), last_week=site.date.max(),
        source_rows=len(raw), unique_weeks=len(site),
        duplicate_rows_removed=len(raw) - len(site),
        unknown_fallow_weeks=int(site.is_fallow_clean.isna().sum()),
        nonweekly_intervals=int(gaps.dropna().ne(7).sum()),
        active_weeks=int(active.sum()), complete_cycles=int(cycles.complete_cycle.sum()),
        censored_cycles=int((~cycles.complete_cycle).sum()),
        active_temperature_observed_pct=100 * observed.sum() / active.sum() if active.any() else np.nan,
        active_temperature_min_c=temperatures.min(),
        active_temperature_mean_c=temperatures.mean(),
        active_temperature_max_c=temperatures.max(),
    )
    diagnostics = []
    for c in cycles.itertuples(index=False):
        period = site.loc[site.date.between(c.cycle_start, c.cycle_last_active_week)]
        measured = period.loc[period.temperature_observed, "temperature_celsius"]
        diagnostics.append(dict(
            locality_id=locality_id, **c._asdict(),
            observed_temperature_weeks=len(measured),
            missing_temperature_weeks=int((~period.temperature_observed).sum()),
            longest_missing_temperature_run_weeks=_longest_true_run(~period.temperature_observed),
            observed_temperature_min_c=measured.min(),
            observed_temperature_mean_c=measured.mean(),
            observed_temperature_max_c=measured.max(),
            observed_weeks_above_14c=int(measured.gt(14).sum()),
            observed_weeks_at_or_above_18c=int(measured.ge(18).sum()),
            observed_weeks_below_4c=int(measured.lt(4).sum()),
            degree_days_weekly_approx=7 * period.temperature_celsius.sum(min_count=len(period)),
            degree_days_include_imputation=bool((~period.temperature_observed).any()),
            reported_treatment_events=int(period.intervention_count.sum()),
            treatment_weeks=int(period.intervention_count.gt(0).sum()),
        ))
    return site, inventory, pd.DataFrame(diagnostics)


def site_config(base: ModelConfig, locality_id: int, setup: dict) -> ModelConfig:
    """Only explicit site attributes may differ; biological defaults stay shared."""
    missing = SITE_FIELDS - set(setup)
    extra = set(setup) - SITE_FIELDS - {"provenance"}
    if missing or extra:
        raise ValueError(f"Locality {locality_id}: missing setup {sorted(missing)}, unsupported keys {sorted(extra)}")
    if not setup.get("provenance"):
        raise ValueError(f"Locality {locality_id}: setup provenance is required")
    values = {key: setup[key] for key in SITE_FIELDS}
    for key, value in values.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value <= 0:
            raise ValueError(f"Locality {locality_id}: {key} must be positive and finite")
    for key in ("cages", "initial_fish"):
        if int(values[key]) != values[key]:
            raise ValueError(f"Locality {locality_id}: {key} must be an integer")
        values[key] = int(values[key])
    return replace(base, locality_id=locality_id, **values)


def compare_localities(data_dir, setups: dict, base: ModelConfig | None = None):
    """Audit every site; replay only sites with declared production assumptions.

    Returns inventory, cycle diagnostics, weekly replay, cycle summary and the
    configurations actually used. Pending sites remain in the first two outputs.
    """
    base = base or ModelConfig()
    exports = discover_exports(data_dir)
    if not exports:
        raise ValueError("No locality time-series exports found")
    inventory, diagnostics, weekly, summaries, configs = [], [], [], [], {}
    for locality_id, path in sorted(exports.items()):
        site, record, cycles = audit_site(path, locality_id)
        diagnostics.append(cycles)
        setup = setups.get(str(locality_id))
        if setup is None:
            record["replay_status"] = "pending_site_setup"
        elif record["complete_cycles"] == 0:
            record["replay_status"] = "no_complete_cycles"
        else:
            cfg = site_config(base, locality_id, setup)
            results, summary = validate_cycles(site, cfg)
            for frame in (results, summary):
                frame.insert(0, "locality_id", locality_id)
            summary["setup_provenance"] = setup["provenance"]
            weekly.append(results)
            summaries.append(summary)
            configs[str(locality_id)] = cfg
            record["replay_status"] = "replayed_with_declared_setup"
        inventory.append(record)

    def combine(frames):
        nonempty = [frame for frame in frames if not frame.empty]
        return pd.concat(nonempty, ignore_index=True) if nonempty else pd.DataFrame()

    return pd.DataFrame(inventory), combine(diagnostics), combine(weekly), combine(summaries), configs
