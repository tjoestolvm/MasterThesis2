from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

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
    # Preserve legacy row-linear interpolation, including endpoint filling.
    # It has no maximum gap length; the observed/imputed flag is retained.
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
