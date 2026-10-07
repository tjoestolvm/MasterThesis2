"""
Stage 1: lice-related burden under conventional farming (research question 1).

Run from this folder (stage1/):

    python run_stage1.py                   build from data/raw, then estimate (no download)
    python run_stage1.py --stages build    one stage group only
    python run_stage1.py --fetch           also re-download the live sources first; overwrites
                                           data/raw in place, so archive data/raw before using it

Stage groups:

    fetch     public data acquisition (BarentsWatch needs BARENTSWATCH_CLIENT_ID/SECRET in .env;
              envreportreg and norkyst_sites are long-running and resumable)
    build     population frame, site-week panel, site-year outcomes, predictors
    analysis  RQ1 diagnostics, estimation, robustness flags, figures

Moved on 2026-10-07 from the Master_thesis repository (commit a4a79cb), where it ran as
phases 1-2 of run_all.py. The code is unchanged; only stages that serve RQ1 were moved.
PreventLice (3.6 GB) is not stored here: data/processed/preventlice_manifest.csv is a
committed input (written by src/build/preventlice_manifest.py from the full download).
A missing script is an error, not a skipped step.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent

FETCH = [
    "src/fetch/nytek.py",
    "src/fetch/barentswatch.py",          # national; 2021-2025 window is a named constant
    "src/fetch/akvakulturregisteret.py",  # layers 0 and 1 -- the frame needs both
    "src/fetch/rensefisk.py",             # cleaner-fish stocking; robustness check only
    "src/fetch/development_licences.py",  # Fiskeridirektoratet development licences and conversions
    "src/fetch/envreportreg.py --resume",  # measured station depth; long-running
    "src/fetch/norkyst_sites.py --resume", # NorKyst-800 at every locality; long-running
]

BUILD = [
    "src/build/technology_flags.py",      # NYTEK covariates; never a population filter
    "src/build/population_frame.py",      # registry state only -- no BarentsWatch
    "src/build/site_week_panel.py",       # canonical intermediate unit
    "src/build/site_year_burden.py",      # RQ1 outcomes
    "src/build/site_geography.py",        # time-varying neighbour geometry
    "src/build/site_depth.py",            # measured locality depth
    "src/build/site_norkyst.py",          # temperature, salinity, current summaries
    "src/build/nonconventional_sites.py", # localities excluded as non-conventional (revision 2026-10-07)
    "src/build/active_neighbours.py",     # neighbour density over farms holding fish
    "src/build/other_only_treatments.py", # 'other treatment'-only weeks, 2024-25 robustness
]

ANALYSIS = [
    "src/analysis/rq1_predictor_diagnostics.py",
    "src/analysis/rq1_estimate.py",       # refuses to run unless the pre-registered fingerprint matches
    "src/analysis/rq1_robustness_flags.py",
    "src/analysis/rq1_figures.py",
    "src/analysis/stage1_model.py",       # revised stage 1 model (2026-10-07): the thesis results
    "src/analysis/stage1_figures.py",     # results in outcome units: low vs high locality, effect curves
    "src/analysis/stage1_overleaf.py",    # assemble the Overleaf text with current tables and figures
]

STAGES = {"fetch": FETCH, "build": BUILD, "analysis": ANALYSIS}

# Build steps whose input is fetched data kept out of git. Without it the step is skipped
# with a notice and the committed output table is used (it was built from that input).
NEEDS_LOCAL = {
    "src/build/site_norkyst.py": ("data/interim/norkyst",
                                  "data/processed/site_norkyst_year.csv and site_norkyst_clim.csv"),
}


def run(entry: str) -> None:
    rel, *args = entry.split()
    if not (ROOT / rel).exists():
        sys.exit(f"MISSING: {rel} -- listed in run_stage1.py but not on disk")
    if rel in NEEDS_LOCAL and not (ROOT / NEEDS_LOCAL[rel][0]).exists():
        folder, committed = NEEDS_LOCAL[rel]
        print(f"\n>>> {entry}\nNOTICE: {folder} is not present (not in git; created by the fetch stage). "
              f"Skipping this step and using the committed {committed}.")
        return
    print(f"\n>>> {entry}")
    # Run as a module so that `from src.x import y` resolves against this folder.
    module = rel[:-3].replace("/", ".").replace("\\", ".")
    if subprocess.run([sys.executable, "-m", module, *args], cwd=ROOT).returncode != 0:
        sys.exit(f"FAILED: {entry}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fetch", action="store_true", help="re-download the live sources first")
    p.add_argument("--stages", type=str, default=None, help="comma-separated subset of: fetch,build,analysis")
    args = p.parse_args()
    if args.stages:
        wanted = [s.strip() for s in args.stages.split(",")]
        unknown = [s for s in wanted if s not in STAGES]
        if unknown:
            sys.exit(f"unknown stage(s): {unknown}. Choose from {list(STAGES)}")
    else:
        wanted = ["fetch", "build", "analysis"] if args.fetch else ["build", "analysis"]
    # recorded by scripts that write a run manifest (src/analysis/rq1_estimate.py)
    os.environ["PIPELINE_COMMAND"] = subprocess.list2cmdline(["python", "run_stage1.py", *sys.argv[1:]])
    for stage in wanted:
        print(f"\n=== {stage.upper()} ===")
        for script in STAGES[stage]:
            run(script)
    print("\nDone.")


if __name__ == "__main__":
    main()
