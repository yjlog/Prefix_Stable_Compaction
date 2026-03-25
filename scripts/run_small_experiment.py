from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.config import load_config
from psc.experiments.runner import ExperimentRunner


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the small PSC experiment.")
    parser.add_argument("--config", default="configs/experiment_openai.yaml")
    args = parser.parse_args()

    config = load_config(PROJECT_ROOT / args.config)
    runner = ExperimentRunner(config, PROJECT_ROOT)
    bundle = runner.run()
    print(f"Wrote results to {(PROJECT_ROOT / config.output_dir).resolve()}")
    print(f"Experiment: {bundle['experiment_name']}")
    print(f"Result rows: {len(bundle['results'])}")


if __name__ == "__main__":
    main()
