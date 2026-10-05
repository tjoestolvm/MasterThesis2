"""Discover data/*.csv, audit every locality and replay configured sites."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from aquaculture_model.outputs import LOCALITIES, organise_output
from aquaculture_model.localities import compare_localities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "lusekoordinering")
    parser.add_argument("--setups", type=Path, default=ROOT / "config/locality_setups.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / LOCALITIES)
    args = parser.parse_args()
    setups = json.loads(args.setups.read_text(encoding="utf-8"))
    inventory, cycles, weekly, summary, configs = compare_localities(args.data_dir, setups)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in [
        ("locality_inventory.csv", inventory), ("cycle_diagnostics.csv", cycles),
        ("simulation_results.csv", weekly), ("cycle_summary.csv", summary),
    ]:
        frame.to_csv(args.output_dir / name, index=False)
    (args.output_dir / "model_configs.json").write_text(
        json.dumps({key: asdict(cfg) for key, cfg in configs.items()}, indent=2) + "\n",
        encoding="utf-8",
    )
    organise_output(args.output_dir, "localities")
    print(inventory[["locality_id", "locality_name", "complete_cycles", "active_temperature_observed_pct", "replay_status"]].to_string(index=False))
    print(f"\nAudited {len(inventory)} localities; replayed {len(configs)} with explicit site setups.")


if __name__ == "__main__":
    main()
