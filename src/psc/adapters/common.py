from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from psc.adapters.base import AdapterOptions, RawRecord
from psc.types import Role, Trace, Turn


ROLE_MAP = {
    "assistant": "assistant",
    "agent": "assistant",
    "model": "assistant",
    "coder": "assistant",
    "user": "user",
    "human": "user",
    "customer": "user",
    "tool": "tool",
    "function": "tool",
    "environment": "tool",
    "observation": "tool",
    "system": "system",
    "developer": "system",
    "instruction": "system",
}


def flatten_content(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [flatten_content(item) for item in content]
        return "\n".join(part for part in parts if part).strip()
    if isinstance(content, dict):
        if "text" in content:
            return flatten_content(content["text"])
        if "content" in content:
            return flatten_content(content["content"])
        if "output_text" in content:
            return flatten_content(content["output_text"])
        return json.dumps(content, ensure_ascii=False, sort_keys=True)
    return str(content).strip()


def normalize_role(raw_role: Any, fallback: Role = "assistant") -> Role:
    role = str(raw_role or "").strip().lower()
    return ROLE_MAP.get(role, fallback)  # type: ignore[return-value]


def infer_trace_id(payload: dict[str, Any], source_path: Path, index: int) -> str:
    for key in ("trace_id", "id", "sample_id", "instance_id", "task_id"):
        value = payload.get(key)
        if value:
            return str(value)
    stem = source_path.stem.replace(" ", "_")
    return f"{stem}_{index:04d}"


def infer_goal(payload: dict[str, Any], turns: list[Turn]) -> str:
    for key in ("goal", "task", "instruction", "prompt"):
        value = payload.get(key)
        if value:
            return flatten_content(value)
    for turn in turns:
        if turn.role == "user":
            return turn.content
    return "Imported benchmark trace."


def split_system_turns(turns: list[Turn]) -> tuple[list[str], list[Turn]]:
    stable_parts: list[str] = []
    remaining: list[Turn] = []
    for turn in turns:
        if turn.role == "system":
            if turn.content:
                stable_parts.append(turn.content)
            continue
        remaining.append(turn)
    return stable_parts, remaining


def build_stable_prefix(system_parts: list[str], options: AdapterOptions, payload: dict[str, Any]) -> str:
    stable_prefix = flatten_content(payload.get("stable_prefix", ""))
    pieces: list[str] = []
    if options.default_stable_prefix:
        pieces.append(options.default_stable_prefix.strip())
    if stable_prefix:
        pieces.append(stable_prefix)
    pieces.extend(part.strip() for part in system_parts if part.strip())
    return "\n\n".join(piece for piece in pieces if piece).strip() or "You are participating in a PSC benchmark trace."


def build_trace_metadata(adapter_name: str, options: AdapterOptions, record: RawRecord) -> dict[str, Any]:
    return {
        "adapter_name": adapter_name,
        "benchmark_name": options.benchmark_name,
        "source_path": str(record.source_path),
        "source_record_index": record.record_index,
    }


def build_trace(
    *,
    adapter_name: str,
    record: RawRecord,
    options: AdapterOptions,
    turns: list[Turn],
) -> Trace:
    system_parts, non_system_turns = split_system_turns(turns)
    payload = record.payload
    return Trace(
        trace_id=infer_trace_id(payload, record.source_path, record.record_index),
        goal=infer_goal(payload, non_system_turns),
        stable_prefix=build_stable_prefix(system_parts, options, payload),
        turns=non_system_turns,
        expected_constraints=[flatten_content(item) for item in payload.get("expected_constraints", payload.get("constraints", [])) if flatten_content(item)],
        expected_next_step=flatten_content(payload.get("expected_next_step", "")),
        success_keywords=[flatten_content(item) for item in payload.get("success_keywords", []) if flatten_content(item)],
        metadata=build_trace_metadata(adapter_name, options, record),
    )

