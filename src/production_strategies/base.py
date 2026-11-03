"""Strategy settings alter inputs, never the shared biological equations."""
from dataclasses import dataclass, replace
import math
import pandas as pd

# Settings a strategy may override in the shared ModelConfig.
OVERRIDES = ("cages", "stocked_cages", "cage_volume_m3", "max_density_kg_m3", "max_fish_per_cage",
             "baseline_cycle_mortality")


@dataclass(frozen=True)
class StrategyConfig:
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
            raise ValueError("Unknown technology")
        if (not isinstance(self.depth_min_m, int) or not isinstance(self.depth_max_m, int)
                or not 1 <= self.depth_min_m <= self.depth_max_m):
            raise ValueError("Depth band must use positive integer metres")
        if (self.technology == "submerged") != (self.lice_exposure_power is not None):
            raise ValueError("lice_exposure_power is required for, and only for, submerged strategies")
        if self.lice_exposure_power is not None:
            if not math.isfinite(self.lice_exposure_power) or self.lice_exposure_power <= 0:
                raise ValueError("lice_exposure_power must be positive and finite")
            if not 1 <= self.lice_reference_depth_min_m <= self.lice_reference_depth_max_m:
                raise ValueError("Lice reference band must use positive, ordered depths")
        for name in ("max_density_kg_m3", "cage_volume_m3"):
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or value <= 0):
                raise ValueError(f"{name} must be positive and finite")
        for name in ("cages", "stocked_cages", "max_fish_per_cage"):
            value = getattr(self, name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
                raise ValueError(f"{name} must be a positive integer")
        mortality = self.baseline_cycle_mortality
        if mortality is not None and (not math.isfinite(mortality) or not 0 <= mortality < 1):
            raise ValueError("baseline_cycle_mortality must be finite and in [0, 1)")


MAX_MISSING_DAYS = 2  # days per week a PreventLice profile may lack


def weekly_depth_temperature(profile: pd.DataFrame, dates, low: int, high: int) -> pd.Series:
    """Uniform depth mean then mean over the week's complete days. Never extrapolate.

    A day counts only when every depth in the band has a value. Up to MAX_MISSING_DAYS
    days of a week may be missing (PreventLice lacks 12 and 16 Nov 2024 at some sites);
    a week with more missing days is rejected. The engine retains its weekly 14 C cap.
    This is an assumed exposure distribution, not observed fish occupancy.
    """
    selected = profile.loc[profile.depth.between(low, high)]
    if selected.duplicated(["date", "depth"]).any():
        raise ValueError("Duplicate PreventLice date/depth")
    grid = selected.pivot(index="date", columns="depth", values="meanTemp")
    result = []
    for start in dates:
        days = pd.date_range(start, periods=7, freq="D")
        values = grid.reindex(index=days, columns=range(low, high+1))
        complete = values.apply(lambda day: all(math.isfinite(v) for v in day), axis=1)
        if (~complete).sum() > MAX_MISSING_DAYS:
            raise ValueError(f"Incomplete temperature profile for week {start:%Y-%m-%d}, band {low}-{high} m")
        result.append(float(values.loc[complete].mean(axis=1).mean()))
    return pd.Series(result, index=pd.DatetimeIndex(dates), name="temperature_celsius")
