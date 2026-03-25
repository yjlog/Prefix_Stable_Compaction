from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.adapters.base import AdapterOptions
from psc.adapters.importer import adapt_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Import raw benchmark traces into PSC-native trace JSON.")
    parser.add_argument("--input", required=True, help="Path to a raw JSON/JSONL file or a directory containing raw trace files.")
    parser.add_argument("--output-dir", required=True, help="Directory where PSC-native trace JSON files will be written.")
    parser.add_argument("--adapter", default="auto", choices=["auto", "generic_messages", "agent_trajectory", "swe_bench", "agent_reward_bench", "weblinx"])
    parser.add_argument("--benchmark-name", default="custom_benchmark")
    parser.add_argument("--stable-prefix-file", help="Optional file whose contents will be prepended to every imported trace as stable prefix.")
    parser.add_argument("--stable-prefix-text", default="", help="Optional inline stable prefix prepended to every imported trace.")
    parser.add_argument("--list-imported", action="store_true", help="Print every imported trace id instead of a short preview.")
    parser.add_argument("--preview-count", type=int, default=10, help="When not using --list-imported, print up to this many imported trace ids.")
    args = parser.parse_args()

    stable_prefix = args.stable_prefix_text
    if args.stable_prefix_file:
        stable_prefix_path = (PROJECT_ROOT / args.stable_prefix_file).resolve() if not Path(args.stable_prefix_file).is_absolute() else Path(args.stable_prefix_file)
        stable_prefix = stable_prefix_path.read_text(encoding="utf-8").strip()

    traces = adapt_path(
        input_path=(PROJECT_ROOT / args.input).resolve() if not Path(args.input).is_absolute() else Path(args.input),
        output_dir=(PROJECT_ROOT / args.output_dir).resolve() if not Path(args.output_dir).is_absolute() else Path(args.output_dir),
        adapter_name=args.adapter,
        options=AdapterOptions(
            benchmark_name=args.benchmark_name,
            default_stable_prefix=stable_prefix,
            source_path=args.input,
        ),
    )
    print(f"Imported {len(traces)} traces into {args.output_dir}")
    if args.list_imported:
        for trace in traces:
            print(f"- {trace.trace_id}: {len(trace.turns)} turns")
        return

    preview_count = max(args.preview_count, 0)
    for trace in traces[:preview_count]:
        print(f"- {trace.trace_id}: {len(trace.turns)} turns")
    remaining = len(traces) - preview_count
    if remaining > 0:
        print(f"... {remaining} additional traces omitted. Use --list-imported to print the full list.")


if __name__ == "__main__":
    main()
