"""Read the weekly site records (data/sites/site_weeks.csv, written by build_site_inputs.py)."""
from functools import lru_cache
from pathlib import Path
import pandas as pd
from .treatments import INTERVENTION_FIELDS


@lru_cache(maxsize=2)
def _read(path):
    return pd.read_csv(path, sep=";")


def load_site_data(csv_path, locality_id):
    """Weekly rows of one site, one row per week, with `date` and the fallow flag `is_fallow_clean`.

    Temperatures come from PreventLice (production_strategies.base); the reported sea
    temperature in the file is not used by the model.
    """
    df = _read(str(Path(csv_path))).loc[lambda d: d.locality_id.eq(locality_id)].copy()
    if df.empty:
        raise ValueError(f"No rows found for locality_id={locality_id}")
    df["date"] = pd.to_datetime(df["week_label"], errors="coerce")
    # Where a week appears twice, keep the row with the most information.
    df["_information"] = df.notna().sum(axis=1)
    df = (df.sort_values(["date", "_information"], ascending=[True, False])
            .drop_duplicates(subset=["date"]).drop(columns="_information").reset_index(drop=True))
    df["is_fallow_clean"] = df["is_fallow"].map(
        lambda v: v if isinstance(v, bool) else {"true": True, "false": False}.get(str(v).strip().lower()))
    df[INTERVENTION_FIELDS] = df[INTERVENTION_FIELDS].fillna("").astype(str)
    df["intervention_count"] = pd.to_numeric(df["intervention_count"], errors="coerce").fillna(0).astype(int)
    return df
