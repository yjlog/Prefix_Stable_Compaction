from __future__ import annotations

import argparse
import json
from pathlib import Path

from datasets import load_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "data" / "benchmarks" / "swe_bench" / "raw"


def sanitize_dataset_id(dataset_id: str) -> str:
    return dataset_id.replace("/", "__").replace(":", "__")


def resolve_output_path(output_root: Path, dataset_id: str, split: str) -> Path:
    dataset_dir = output_root / sanitize_dataset_id(dataset_id)
    dataset_dir.mkdir(parents=True, exist_ok=True)
    return dataset_dir / f"{split}.jsonl"


def main() -> None:
    parser = argparse.ArgumentParser(description="Download an official SWE-bench dataset split and store it locally as raw JSONL.")
    parser.add_argument(
        "--dataset-id",
        default="SWE-bench/SWE-bench",
        help="Official Hugging Face dataset id, for example SWE-bench/SWE-bench, SWE-bench/SWE-bench_Lite, or SWE-bench/SWE-bench_Verified.",
    )
    parser.add_argument("--split", default="test", help="Dataset split to download, for example test or dev.")
    parser.add_argument(
        "--output-root",
        default=str(DEFAULT_OUTPUT_ROOT),
        help="Root directory under which the raw JSONL file will be written.",
    )
    parser.add_argument(
        "--max-records",
        type=int,
        help="Optional record limit for smoke tests. When omitted, writes the full split without modifying individual records.",
    )
    args = parser.parse_args()

    output_root = Path(args.output_root)
    if not output_root.is_absolute():
        output_root = (PROJECT_ROOT / output_root).resolve()
    output_path = resolve_output_path(output_root, args.dataset_id, args.split)

    dataset = load_dataset(args.dataset_id, split=args.split)
    limit = args.max_records if args.max_records and args.max_records > 0 else None

    written = 0
    with output_path.open("w", encoding="utf-8") as handle:
        for record in dataset:
            if limit is not None and written >= limit:
                break
            json.dump(dict(record), handle, ensure_ascii=False)
            handle.write("\n")
            written += 1

    print(f"Downloaded {written} records from {args.dataset_id} [{args.split}]")
    print(f"Raw JSONL written to {output_path}")
    if limit is not None:
        print("Record limit was enabled for smoke testing; raw row contents were preserved for the exported subset.")


if __name__ == "__main__":
    main()
