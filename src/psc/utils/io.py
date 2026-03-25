from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    serializable = asdict(payload) if is_dataclass(payload) else payload
    with path.open("w", encoding="utf-8") as handle:
        json.dump(serializable, handle, indent=2, ensure_ascii=False)


def append_jsonl(path: Path, payload: Any) -> None:
    serializable = asdict(payload) if is_dataclass(payload) else payload
    with path.open("a", encoding="utf-8") as handle:
        json.dump(serializable, handle, ensure_ascii=False)
        handle.write("\n")


def write_text(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8") as handle:
        handle.write(content)
