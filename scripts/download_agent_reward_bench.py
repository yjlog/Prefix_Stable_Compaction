from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote

import requests
from huggingface_hub import HfApi


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.utils.io import ensure_dir, write_json


DATASET_ID = "McGill-NLP/agent-reward-bench"
DEFAULT_PREFIX = (
    "cleaned/assistantbench/GenericAgent-gpt-4o-2024-11-20/"
    "GenericAgent-gpt-4o-2024-11-20_on_assistantbench.improved.validation"
)


def _download_json(path: str) -> dict:
    url = f"https://huggingface.co/datasets/{DATASET_ID}/resolve/main/{quote(path)}"
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="Download a small AgentRewardBench trajectory sample into local JSON files.")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX, help="Dataset prefix under the Hugging Face repo to sample from.")
    parser.add_argument("--output-dir", default="data/benchmarks/agent_reward_bench/raw/sample_assistantbench_gpt4o_validation")
    parser.add_argument("--max-files", type=int, default=3)
    args = parser.parse_args()

    output_dir = ensure_dir((PROJECT_ROOT / args.output_dir).resolve())
    api = HfApi()
    files = [
        item
        for item in api.list_repo_files(DATASET_ID, repo_type="dataset")
        if item.startswith(args.prefix) and item.endswith(".json")
    ]
    files = sorted(files)[: max(args.max_files, 0)]

    manifest = {"dataset_id": DATASET_ID, "prefix": args.prefix, "files": []}
    for remote_path in files:
        payload = _download_json(remote_path)
        local_name = Path(remote_path).name
        local_path = output_dir / local_name
        write_json(local_path, payload)
        manifest["files"].append({"remote_path": remote_path, "local_path": str(local_path)})
        print(f"Downloaded {remote_path} -> {local_path}")

    write_json(output_dir / "manifest.json", manifest)
    print(f"Saved {len(files)} AgentRewardBench trajectories into {output_dir}")


if __name__ == "__main__":
    main()
