"""Check of the pre-2024 fill-in: detailed 2024-25 records against the same records in the old format.

Before 2024 the reports give non-medicinal treatments only as 'ikke-medikamentell' and partial
treatments without a cage count; the model fills these with the 2024-25 averages. For every cycle
in results/simulation/runs stocked from 2024, this runs all strategies twice: with the records as reported,
and with the records reduced to the pre-2024 format (non-medicinal methods -> 'ikke-medikamentell',
cage counts dropped). If the averages are adequate, results should be close.

Writes results/simulation/runs/averages_check.csv (per cycle, strategy and format) and
averages_check_summary.csv.

    python run_averages_check.py [--workers N]
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import re
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.parameters import load_parameters
from run_all import PARAMETER_FILES, RUNS, complete_cycles, cut_capacity, model_inputs, simulate

NONMEDICINAL = ("termisk behandling", "mekanisk behandling", "ferskvannsbehandling", "annen behandling")


def old_format(active):
    """The treatment records as reported before 2024."""
    active = active.copy()
    def methods(text):
        return " | ".join("ikke-medikamentell" if m.strip() in NONMEDICINAL else m.strip()
                          for m in str(text).split("|")) if isinstance(text, str) else text
    active["intervention_methods"] = active.intervention_methods.map(methods)
    active["intervention_notes"] = active.intervention_notes.map(
        lambda text: re.sub(r";\s*Antall merder:\s*\d+", "", text) if isinstance(text, str) else text)
    return active


def check(row):
    """All strategies of one cycle with the records as reported and in the pre-2024 format."""
    row = pd.Series(row)
    inputs, params = model_inputs(row), load_parameters(*PARAMETER_FILES)
    po = cut_capacity(row, params)
    out = []
    for name, schedule in (("reported", None), ("pre_2024_format", old_format)):
        result, _ = simulate(inputs, params, po, schedule)
        out.append(result.assign(key=row.key, records=name))
    return pd.concat(out, ignore_index=True)


def main(workers):
    cycles = [c for c in complete_cycles() if c["stocked"] >= pd.Timestamp("2024-01-01")]
    with ProcessPoolExecutor(workers) as pool:
        data = pd.concat(pool.map(check, cycles), ignore_index=True)
    data.to_csv(RUNS / "averages_check.csv", index=False)
    wide = data.pivot_table(index=["key", "scenario_id"], columns="records",
                            values=["lcop_nok_per_kg_round", "production_weeks", "treatment_weeks"])
    diff = (wide.xs("pre_2024_format", axis=1, level=1) - wide.xs("reported", axis=1, level=1)).reset_index()
    gap = data.pivot_table(index=["key", "records"], columns="scenario_id", values="lcop_nok_per_kg_round")
    gap = gap.sub(gap["conventional"], axis=0).drop(columns="conventional")
    gap_diff = (gap.xs("pre_2024_format", level="records") - gap.xs("reported", level="records")).stack()
    summary = pd.DataFrame({
        "cycles": diff.groupby("scenario_id").key.nunique(),
        "median_lcop_diff": diff.groupby("scenario_id").lcop_nok_per_kg_round.median(),
        "mean_abs_lcop_diff": diff.groupby("scenario_id").lcop_nok_per_kg_round.apply(lambda s: s.abs().mean()),
        "median_weeks_diff": diff.groupby("scenario_id").production_weeks.median(),
        "median_gap_diff": gap_diff.groupby(level="scenario_id").median(),
        "mean_abs_gap_diff": gap_diff.abs().groupby(level="scenario_id").mean()}).round(3)
    summary.to_csv(RUNS / "averages_check_summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check the pre-2024 treatment averages on 2024-25 cycles.")
    parser.add_argument("--workers", type=int, default=6)
    main(parser.parse_args().workers)
