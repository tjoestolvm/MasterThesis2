"""A gallery of week-by-week cycle figures across production areas and years, for inspection.

Draws the same figure as the thesis example (results.figures.example_cycle) for a sample of complete
cycles: in every production area, one cycle per stocking year (at most YEARS_PER_AREA), drawn at
random with a fixed seed from the cycles where every strategy reached harvest. The gallery is for
inspection, not a thesis output; the thesis examples are EXAMPLE_CYCLES in run_all.py.

Output: results/simulation/examples/area_<nn>/<year>_<site name>_<cycle key>.png (and a listing,
results/simulation/examples/cycles.csv with the cycle's conditions and cost gaps).

    python run_examples.py [--years-per-area 4] [--seed 0]
"""
import argparse
import re
import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from results import sites, figures
from run_all import RUNS, complete_cycles

OUT = ROOT / "results/simulation/examples"


def sample(summary, years_per_area, seed):
    """One cycle per area and stocking year among cycles where every strategy harvested."""
    harvested = summary.groupby("key").policy_status.transform(lambda x: x.eq("harvested").all())
    conv = summary[harvested & summary.scenario_id.eq("conventional")].copy()
    conv["year"] = conv.stocked.dt.year
    picked = conv.groupby(["production_area_code", "year"]).sample(1, random_state=seed)
    return picked.groupby("production_area_code").head(years_per_area).sort_values(["production_area_code", "year"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--years-per-area", type=int, default=4)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    summary = sites.load_summary(RUNS, {c["key"] for c in complete_cycles()})
    cycles = sites.cycle_results(summary)
    picked = sample(summary, a.years_per_area, a.seed)
    for old in OUT.glob("area_*/*.png"):  # the sample changes with the cycle selection
        old.unlink()
    listing = []
    for c in picked.itertuples():
        folder = OUT / f"area_{c.production_area_code:02d}"
        folder.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^\w]+", "_", c.locality_name).strip("_")
        path = folder / f"{c.year}_{name}_{c.key}"
        weekly = pd.read_csv(RUNS / "cycles" / c.key / "weekly_results.csv")
        figures.example_cycle(weekly, path, title=f"{c.locality_name} ({c.locality_id}), production area "
                              f"{c.production_area_code}, stocked {c.stocked:%d %b %Y}", observed_fallow=c.observed_fallow_start)
        path.with_suffix(".pdf").unlink()  # PNG is enough for inspection
        row = cycles.loc[c.key]
        listing.append(dict(file=path.relative_to(OUT).with_suffix(".png").as_posix(), key=c.key,
                            site=c.locality_name, area=c.production_area_code, stocked=c.stocked.date(),
                            treatment_weeks=c.treatment_weeks, mean_temperature_c=round(c.mean_temperature_c, 1),
                            **{f"gap_{s}": round(row[f"gap_{s}"], 2) for s in sites.ALTERNATIVES}))
        print(path.relative_to(ROOT).as_posix())
    pd.DataFrame(listing).to_csv(OUT / "cycles.csv", index=False)
    print(f"{len(listing)} figures in {OUT.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
