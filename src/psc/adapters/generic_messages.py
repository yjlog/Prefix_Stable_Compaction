from __future__ import annotations

from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.common import build_trace, flatten_content, normalize_role
from psc.types import Turn


class GenericMessagesAdapter:
    name = "generic_messages"

    def adapt_record(self, record: RawRecord, options: AdapterOptions):
        payload = record.payload
        raw_messages = (
            payload.get("messages")
            or payload.get("conversation")
            or payload.get("turns")
            or payload.get("items")
            or []
        )

        turns: list[Turn] = []
        for index, raw_message in enumerate(raw_messages, start=1):
            role = normalize_role(raw_message.get("role") or raw_message.get("speaker") or raw_message.get("author"), fallback="assistant")
            content = flatten_content(
                raw_message.get("content")
                or raw_message.get("text")
                or raw_message.get("message")
                or raw_message.get("value")
            )
            if not content:
                continue
            turn_id = str(raw_message.get("turn_id") or raw_message.get("id") or f"{role}_{index}")
            metadata = {key: value for key, value in raw_message.items() if key not in {"role", "speaker", "author", "content", "text", "message", "value", "turn_id", "id"}}
            turns.append(Turn(turn_id=turn_id, role=role, content=content, metadata=metadata))

        return build_trace(
            adapter_name=self.name,
            record=record,
            options=options,
            turns=turns,
        )

