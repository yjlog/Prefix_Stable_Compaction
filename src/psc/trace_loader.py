from __future__ import annotations

from pathlib import Path

from psc.types import Trace, Turn
from psc.utils.io import read_json


def _build_stable_prefix(raw: dict) -> str:
    template = raw.get("stable_prefix_template")
    if not template:
        return raw["stable_prefix"]

    header = template.get("header", "").strip()
    body_unit = template.get("body_unit", "").strip()
    footer = template.get("footer", "").strip()
    repeat = int(template.get("repeat", 1))

    parts: list[str] = []
    if header:
        parts.append(header)
    if body_unit and repeat > 0:
        parts.extend([body_unit] * repeat)
    if footer:
        parts.append(footer)
    return "\n".join(parts).strip()


def load_trace(path: Path) -> Trace:
    raw = read_json(path)
    turns = [Turn(**turn) for turn in raw.get("turns", [])]
    return Trace(
        trace_id=raw["trace_id"],
        goal=raw["goal"],
        stable_prefix=_build_stable_prefix(raw),
        turns=turns,
        expected_constraints=list(raw.get("expected_constraints", [])),
        expected_next_step=raw.get("expected_next_step", ""),
        success_keywords=list(raw.get("success_keywords", [])),
        metadata=dict(raw.get("metadata", {})),
    )


def load_traces(data_dir: Path) -> list[Trace]:
    flat_files = sorted(data_dir.glob("*.json"))
    if flat_files:
        return [load_trace(path) for path in flat_files]

    nested_trace_files = sorted(data_dir.rglob("trace.json"))
    return [load_trace(path) for path in nested_trace_files]
