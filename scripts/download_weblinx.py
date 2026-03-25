from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from datasets import load_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.utils.io import ensure_dir, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and group a small WebLINX sample by demo.")
    parser.add_argument("--dataset-id", default="McGill-NLP/WebLINX")
    parser.add_argument("--split", default="validation")
    parser.add_argument("--output-dir", default="data/benchmarks/weblinx/raw/validation_grouped_sample")
    parser.add_argument("--max-demos", type=int, default=3)
    parser.add_argument("--max-rows", type=int, default=400)
    parser.add_argument("--cache-dir", default="data/hf_cache")
    args = parser.parse_args()

    output_dir = ensure_dir((PROJECT_ROOT / args.output_dir).resolve())
    cache_dir = ensure_dir((PROJECT_ROOT / args.cache_dir).resolve())

    split_expr = f"{args.split}[:{max(args.max_rows, 1)}]"
    dataset = load_dataset(args.dataset_id, split=split_expr, cache_dir=str(cache_dir))
    grouped: dict[str, list[dict]] = defaultdict(list)
    ordered_demos: list[str] = []

    for row in dataset:
        demo = str(row["demo"])
        if demo not in grouped:
            if len(ordered_demos) >= max(args.max_demos, 0):
                continue
            ordered_demos.append(demo)
        grouped[demo].append(dict(row))

    manifest = {
        "dataset_id": args.dataset_id,
        "split": args.split,
        "max_rows": args.max_rows,
        "max_demos": args.max_demos,
        "files": [],
    }
    for demo in ordered_demos:
        steps = sorted(grouped[demo], key=lambda item: int(item.get("turn", 0)))
        payload = {
            "dataset_id": args.dataset_id,
            "benchmark_schema": "weblinx_grouped",
            "demo": demo,
            "split": args.split,
            "steps": steps,
        }
        local_path = output_dir / f"{demo}.json"
        write_json(local_path, payload)
        manifest["files"].append({"demo": demo, "local_path": str(local_path), "step_count": len(steps)})
        print(f"Saved demo {demo} with {len(steps)} steps -> {local_path}")

    write_json(output_dir / "manifest.json", manifest)
    print(f"Saved {len(ordered_demos)} grouped WebLINX demos into {output_dir}")


if __name__ == "__main__":
    main()
