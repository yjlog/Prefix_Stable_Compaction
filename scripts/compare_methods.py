from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.config import load_config
from psc.experiments.compare import render_comparison_table
from psc.experiments.runner import ExperimentRunner
from psc.utils.io import read_json, write_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare PSC methods on the small experiment bundle.")
    parser.add_argument("--config", default="configs/experiment_openai.yaml")
    parser.add_argument("--rerun", action="store_true", help="Rerun the experiment before rendering the comparison table.")
    args = parser.parse_args()

    config = load_config(PROJECT_ROOT / args.config)
    results_path = (PROJECT_ROOT / config.output_dir / f"{config.experiment_name}_results.json").resolve()
    if args.rerun or not results_path.exists():
        runner = ExperimentRunner(config, PROJECT_ROOT)
        bundle = runner.run()
    else:
        bundle = read_json(results_path)
    table = render_comparison_table(bundle["comparison"])
    print(table)
    write_text((PROJECT_ROOT / config.output_dir / f"{config.experiment_name}_comparison.md").resolve(), table)


if __name__ == "__main__":
    main()
