"""Run all complete historical cycles with one immutable configuration."""
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from aquaculture_model.outputs import HISTORICAL, organise_output
from aquaculture_model import ModelConfig, detect_cycles, validate_cycles
from aquaculture_model.io import load_site_data
from aquaculture_model.validation import plot_validation


def main():
    cfg = ModelConfig()
    site = load_site_data(ROOT / "data" / "lusekoordinering" / "naveide_timeseries.csv", cfg.locality_id)
    results, summary = validate_cycles(site, cfg)
    if summary.empty:
        raise RuntimeError("No complete historical production cycles detected.")
    output = ROOT / HISTORICAL
    output.mkdir(parents=True, exist_ok=True)
    results.to_csv(output / "simulation_results_all_cycles.csv", index=False)
    summary.to_csv(output / "cycle_summary.csv", index=False)
    detect_cycles(site).to_csv(output / "detected_cycles.csv", index=False)
    (output / "model_config.json").write_text(json.dumps(asdict(cfg), indent=2) + "\n")
    plot_validation(results, summary, cfg, output)
    organise_output(output, "historical")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
