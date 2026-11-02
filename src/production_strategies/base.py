"""Strategy settings alter inputs, never the shared biological equations."""
from dataclasses import dataclass, replace
import math
import pandas as pd

@dataclass(frozen=True)
class StrategyConfig:
    scenario_id: str
    technology: str
    temperature_source: str
    depth_min_m: int = 1
    depth_max_m: int = 15
    retained_episode_parity: int | None = None
    assume_reported_delousing_indication: bool = False
    minimum_site_depth_m: float | None = None
    air_access_assumed: bool = False
    adequate_oxygen_assumed: bool = True

    max_density_kg_m3: float | None = None
    cage_volume_m3: float | None = None
    cages: int | None = None

    baseline_cycle_mortality: float | None = None

    # Site-specific lice protection (submerged): keep R**power of eligible lice
    # episodes, R = pressure-weighted copepodid density in the fish band relative
    # to the reference band. None keeps the parity rule or all episodes.
    lice_exposure_power: float | None = None
    lice_reference_depth_min_m: int = 1
    lice_reference_depth_max_m: int = 15
    # Fixed share of eligible lice episodes kept, instead of R**power (submerged) or none
    # (semi-closed); a sensitivity on the assumed protection (Partiell budsjetteringsmodell).
    retained_lice_share: float | None = None

    def model_config(self, shared):
        """Derive explicit scenario parameters; keep shared defaults immutable."""
        changes = {name: getattr(self, name) for name in ("max_density_kg_m3", "cage_volume_m3", "cages", "baseline_cycle_mortality")
                   if getattr(self, name) is not None}
        return replace(shared, **changes)

    def __post_init__(self):
        if self.technology not in {"conventional", "submerged", "semi_closed"}:
            raise ValueError("Unknown technology")
        if self.temperature_source not in {"original", "preventlice"}:
            raise ValueError("Unknown temperature source")
        if (not isinstance(self.depth_min_m, int) or not isinstance(self.depth_max_m, int)
                or not 1 <= self.depth_min_m <= self.depth_max_m):
            raise ValueError("Depth band must use positive integer metres")
        if self.retained_episode_parity not in (None, 0, 1):
            raise ValueError("Episode parity must be 0, 1 or None")
        if self.lice_exposure_power is not None:
            if self.technology != "submerged":
                raise ValueError("Lice-exposure treatment retention applies to submerged strategies only")
            if self.retained_episode_parity is not None:
                raise ValueError("Use either episode parity or lice-exposure retention, not both")
            if not math.isfinite(self.lice_exposure_power) or self.lice_exposure_power <= 0:
                raise ValueError("lice_exposure_power must be positive and finite")
            if not 1 <= self.lice_reference_depth_min_m <= self.lice_reference_depth_max_m:
                raise ValueError("Lice reference band must use positive, ordered depths")
        for name in ("max_density_kg_m3", "cage_volume_m3"):
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or value <= 0):
                raise ValueError(f"{name} must be positive and finite")
        if self.cages is not None and (isinstance(self.cages, bool) or not isinstance(self.cages, int) or self.cages < 1):
            raise ValueError("cages must be a positive integer")
        share = self.retained_lice_share
        if share is not None and (not math.isfinite(share) or not 0 <= share <= 1):
            raise ValueError("retained_lice_share must be in [0, 1]")
        mortality = self.baseline_cycle_mortality
        if mortality is not None and (not math.isfinite(mortality) or not 0 <= mortality < 1):
            raise ValueError("baseline_cycle_mortality must be finite and in [0, 1)")
        if self.technology == "semi_closed" and self.retained_episode_parity is not None:
            raise ValueError("Semi-closed removes all eligible episodes, not alternate episodes")
        if self.technology == "semi_closed" and not self.adequate_oxygen_assumed:
            raise ValueError("Semi-closed currently requires assumed adequate oxygen")
        if self.technology == "conventional" and self.retained_episode_parity is not None:
            raise ValueError("Conventional reference must retain historical episodes")
        if self.technology == "submerged" and not self.air_access_assumed:
            raise ValueError("This submerged model requires assumed functioning air access")
        if self.minimum_site_depth_m is not None and (
            not math.isfinite(self.minimum_site_depth_m) or self.minimum_site_depth_m <= self.depth_max_m
        ):
            raise ValueError("Required site depth must exceed occupied band bottom")


def weekly_depth_temperature(profile: pd.DataFrame, dates, low: int, high: int) -> pd.Series:
    """Require every day and integer depth. Never extrapolate or fill missing data.

    Uniform depth mean then seven-day mean; engine retains its weekly 14 C cap.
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
        if values.isna().any().any() or not all(math.isfinite(v) for v in values.to_numpy().ravel()):
            raise ValueError(f"Incomplete temperature profile for week {start:%Y-%m-%d}, band {low}-{high} m")
        result.append(float(values.mean(axis=1).mean()))
    return pd.Series(result, index=pd.DatetimeIndex(dates), name="temperature_celsius")
