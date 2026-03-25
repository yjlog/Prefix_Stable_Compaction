from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.swebench import SWEBenchSubsetRunner, load_swebench_run_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a minimal SWE-bench subset solver loop with PSC-compatible trace collection.")
    parser.add_argument("--config", default="configs/swe_bench_small.yaml")
    args = parser.parse_args()

    config_path = (PROJECT_ROOT / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config)
    config = load_swebench_run_config(config_path)
    runner = SWEBenchSubsetRunner(config, PROJECT_ROOT)
    bundle = runner.run()
    print(f"Completed SWE-bench subset run: {bundle['run_name']}")
    print(f"Instances processed: {bundle['instance_count']}")
    for item in bundle["runs"]:
        print(f"- {item['instance_id']}: status={item['status']} task_success={item['evaluation'].get('task_success')}")


if __name__ == "__main__":
    main()
