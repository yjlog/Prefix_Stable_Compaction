from __future__ import annotations

from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.common import build_trace, flatten_content, normalize_role
from psc.types import Turn


class AgentTrajectoryAdapter:
    name = "agent_trajectory"

    def adapt_record(self, record: RawRecord, options: AdapterOptions):
        payload = record.payload
        raw_steps = payload.get("steps") or payload.get("events") or payload.get("trajectory") or []

        turns: list[Turn] = []
        for index, raw_step in enumerate(raw_steps, start=1):
            raw_role = (
                raw_step.get("role")
                or raw_step.get("actor")
                or raw_step.get("source")
                or raw_step.get("speaker")
                or raw_step.get("type")
            )
            role = normalize_role(raw_role, fallback="assistant")
            content = flatten_content(
                raw_step.get("content")
                or raw_step.get("message")
                or raw_step.get("text")
                or raw_step.get("observation")
                or raw_step.get("action")
                or raw_step.get("value")
            )
            if not content:
                continue
            turn_id = str(raw_step.get("turn_id") or raw_step.get("id") or f"{role}_{index}")
            metadata = {key: value for key, value in raw_step.items() if key not in {"role", "actor", "source", "speaker", "type", "content", "message", "text", "observation", "action", "value", "turn_id", "id"}}
            turns.append(Turn(turn_id=turn_id, role=role, content=content, metadata=metadata))

        return build_trace(
            adapter_name=self.name,
            record=record,
            options=options,
            turns=turns,
        )

