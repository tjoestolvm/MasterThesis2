"""Strategy settings alter inputs, never the shared biological equations."""
from dataclasses import dataclass, replace
from pathlib import Path
import json
import numpy as np
import pandas as pd

# Settings a strategy may override in the shared ModelConfig.
OVERRIDES = ("cages", "stocked_cages", "cage_volume_m3", "max_density_kg_m3", "max_fish_per_cage",
             "baseline_cycle_mortality")


@dataclass(frozen=True)
class StrategyConfig:
    """One production technology: its depth band, the ModelConfig settings it overrides and, for
    submerged cages, the lice-exposure rule."""
    scenario_id: str
    technology: str
    depth_min_m: int = 1
    depth_max_m: int = 15

    cages: int | None = None
    stocked_cages: int | None = None
    cage_volume_m3: float | None = None
    max_density_kg_m3: float | None = None
    max_fish_per_cage: int | None = None
    baseline_cycle_mortality: float | None = None

    # Submerged only: keep R**power of the lice treatment weeks, R = pressure-weighted
    # copepodid density in the fish band relative to the reference band.
    lice_exposure_power: float | None = None
    lice_reference_depth_min_m: int = 1
    lice_reference_depth_max_m: int = 15

    def model_config(self, shared):
        """Derive explicit scenario parameters; keep shared defaults immutable."""
        return replace(shared, **{name: getattr(self, name) for name in OVERRIDES
                                  if getattr(self, name) is not None})

    def __post_init__(self):
        if self.technology not in {"conventional", "submerged", "semi_closed"}:
            raise ValueError(f"Unknown technology {self.technology}")
        if (self.technology == "submerged") != (self.lice_exposure_power is not None):
            raise ValueError("lice_exposure_power is required for, and only for, submerged strategies")


def load_strategies(path):
    """Strategies from a JSON list; keys starting with '_' (sources) are not settings."""
    return [StrategyConfig(**{k: v for k, v in settings.items() if not k.startswith("_")})
            for settings in json.loads(Path(path).read_text(encoding="utf-8"))]


MAX_MISSING_DAYS = 2  # days per week a PreventLice profile may lack


def weekly_depth_temperature(profile, dates, low, high):
    """Mean temperature over the depths low..high m and the days of each week. Never extrapolate.

    A day counts only when every depth in the band has a value. Up to MAX_MISSING_DAYS
    days of a week may be missing (PreventLice lacks 12 and 16 Nov 2024 at some sites);
    a week with more missing days is rejected. This is an assumed exposure distribution,
    not observed fish occupancy.
    """
    dates = pd.DatetimeIndex(dates)
    days = pd.date_range(dates.min(), dates.max() + pd.Timedelta(days=6), freq="D")
    band = profile.loc[profile.depth.between(low, high) & profile.date.between(days[0], days[-1])]
    if band.duplicated(["date", "depth"]).any():
        raise ValueError("Duplicate PreventLice date/depth")
    grid = band.pivot(index="date", columns="depth", values="meanTemp").reindex(index=days, columns=range(low, high + 1))
    daily = grid.mean(axis=1).where(grid.notna().all(axis=1)).to_numpy()
    weeks = daily[days.get_indexer(dates)[:, None] + np.arange(7)]  # one row of seven days per week
    missing = np.isnan(weeks).sum(axis=1)
    if (missing > MAX_MISSING_DAYS).any():
        start = dates[np.argmax(missing > MAX_MISSING_DAYS)]
        raise ValueError(f"Incomplete temperature profile for week {start:%Y-%m-%d}, band {low}-{high} m")
    return pd.Series(np.nanmean(weeks, axis=1), index=dates, name="temperature_celsius")


def with_temperature(active, profile, strategy):
    """The weekly records with the temperature of the strategy's depth band."""
    data = active.copy()
    data["temperature_celsius"] = weekly_depth_temperature(
        profile, data.date, strategy.depth_min_m, strategy.depth_max_m).to_numpy()
    return data
