"""
Treatment weeks whose only record is BarentsWatch's 'annen behandling' (other treatment).

BarentsWatch introduced detailed non-medicinal treatment types in 2024, including
an unspecified 'other' type. Weeks recorded only as 'other' are 21% of 2024
treatment weeks, so the 2024-2025 treatment counts are not fully comparable with
2021-2023. The robustness check removes these weeks from the treatment outcome.

Writes:
    data/processed/other_only_treatments.csv   site_nr, iso_year, n_trtrec_weeks_other_only
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.build.site_year_burden import _b

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "data" / "interim" / "site_week_panel.parquet"
OUT = ROOT / "data" / "processed" / "other_only_treatments.csv"
SPECIFIC = ["treatment_bath_week", "treatment_feed_week", "treatment_mechanical_week",
            "treatment_thermal_week", "treatment_freshwater_week"]


def main() -> None:
    p = pd.read_parquet(PANEL)
    fish = p["fish_status"].eq("reported_fish_present")
    other = _b(p["treatment_other_nonmed_week"])
    specific = pd.concat([_b(p[c]) for c in SPECIFIC], axis=1).any(axis=1)
    p["other_only"] = fish & _b(p["treatment_recorded_week"]) & other & ~specific
    out = (p.groupby(["site_nr", "iso_year"])["other_only"].sum()
             .rename("n_trtrec_weeks_other_only").reset_index())
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {OUT.relative_to(ROOT)}; other-only treatment weeks by year:")
    print(out.groupby("iso_year")["n_trtrec_weeks_other_only"].sum().to_string())


if __name__ == "__main__":
    main()
