from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from psc.adapters.agent_trajectory import AgentTrajectoryAdapter
from psc.adapters.agent_reward_bench import AgentRewardBenchAdapter
from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.generic_messages import GenericMessagesAdapter
from psc.adapters.swe_bench import SWEBenchAdapter
from psc.adapters.weblinx import WebLINXAdapter
from psc.types import Trace
from psc.utils.io import ensure_dir, read_json, write_json


ADAPTERS = {
    "agent_reward_bench": AgentRewardBenchAdapter(),
    "weblinx": WebLINXAdapter(),
    "generic_messages": GenericMessagesAdapter(),
    "agent_trajectory": AgentTrajectoryAdapter(),
    "swe_bench": SWEBenchAdapter(),
}


def _load_records(path: Path) -> list[RawRecord]:
    if path.is_dir():
        records: list[RawRecord] = []
        for child in sorted(path.glob("*")):
            if child.stem.lower() == "manifest":
                continue
            if child.suffix.lower() not in {".json", ".jsonl"}:
                continue
            records.extend(_load_records(child))
        return records

    if path.suffix.lower() == ".jsonl":
        records = []
        with path.open("r", encoding="utf-8") as handle:
            for index, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                records.append(RawRecord(payload=json.loads(stripped), source_path=path, record_index=index))
        return records

    payload = read_json(path)
    if isinstance(payload, list):
        return [RawRecord(payload=item, source_path=path, record_index=index) for index, item in enumerate(payload, start=1)]
    return [RawRecord(payload=payload, source_path=path, record_index=1)]


def _detect_adapter_name(record: RawRecord) -> str:
    payload = record.payload
    if {"instance_id", "repo", "base_commit", "problem_statement"}.issubset(payload):
        return "swe_bench"
    if {"benchmark", "agent", "model", "steps"}.issubset(payload):
        return "agent_reward_bench"
    if {"demo", "steps"}.issubset(payload):
        return "weblinx"
    if any(key in payload for key in ("messages", "conversation", "turns", "items")):
        return "generic_messages"
    if any(key in payload for key in ("steps", "events", "trajectory")):
        return "agent_trajectory"
    raise ValueError(
        f"Could not auto-detect adapter for record from {record.source_path}. "
        "Expected message-style keys (messages/conversation/turns) or trajectory-style keys (steps/events/trajectory)."
    )


def adapt_path(
    *,
    input_path: Path,
    output_dir: Path,
    adapter_name: str = "auto",
    options: AdapterOptions | None = None,
) -> list[Trace]:
    options = options or AdapterOptions()
    records = _load_records(input_path)
    ensure_dir(output_dir)
    traces: list[Trace] = []

    for record in records:
        resolved_adapter_name = adapter_name if adapter_name != "auto" else _detect_adapter_name(record)
        adapter = ADAPTERS.get(resolved_adapter_name)
        if adapter is None:
            raise KeyError(f"Unknown adapter: {resolved_adapter_name}")
        trace = adapter.adapt_record(record, options)
        traces.append(trace)
        write_json(output_dir / f"{trace.trace_id}.json", trace)

    return traces
