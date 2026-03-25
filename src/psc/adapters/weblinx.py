from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.common import build_trace_metadata, flatten_content
from psc.types import Trace, Turn


def _slugify(value: str, *, max_length: int = 100) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", value).strip("._-")
    return slug[:max_length] or "weblinx_trace"


def _truncate(text: str, *, limit: int = 1600) -> str:
    normalized = text.strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3].rstrip() + "..."


class WebLINXAdapter:
    name = "weblinx"

    def adapt_record(self, record: RawRecord, options: AdapterOptions) -> Trace:
        payload = record.payload
        demo = flatten_content(payload.get("demo")) or record.source_path.stem
        split = flatten_content(payload.get("split"))
        steps = sorted(payload.get("steps") or [], key=lambda item: int(item.get("turn", 0)))

        trace_id = _slugify(f"weblinx_{split}_{demo}")
        goal = flatten_content(payload.get("goal"))
        if not goal:
            for step in steps:
                utterance = flatten_content(step.get("utterances"))
                if utterance:
                    goal = utterance
                    break
        goal = goal or f"Replay WebLINX demonstration {demo}."

        stable_prefix_parts = [options.default_stable_prefix.strip()] if options.default_stable_prefix else []
        stable_prefix_parts.extend(
            part
            for part in [
                "You are replaying a WebLINX multi-turn web navigation demonstration for PSC experiments.",
                f"Demo: {demo}" if demo else "",
                f"Split: {split}" if split else "",
                f"Source dataset: {flatten_content(payload.get('dataset_id'))}" if payload.get("dataset_id") else "",
            ]
            if part
        )
        stable_prefix = "\n\n".join(stable_prefix_parts).strip() or "You are replaying a WebLINX demonstration."

        turns: list[Turn] = []
        last_user_utterance = ""
        for index, step in enumerate(steps, start=1):
            utterance = flatten_content(step.get("utterances"))
            if utterance and utterance != last_user_utterance:
                turns.append(
                    Turn(
                        turn_id=f"user_turn_{index:03d}",
                        role="user",
                        content=utterance,
                        metadata={"turn": step.get("turn"), "demo": demo},
                    )
                )
                last_user_utterance = utterance

            action = flatten_content(step.get("action"))
            if action:
                turns.append(
                    Turn(
                        turn_id=f"assistant_turn_{index:03d}",
                        role="assistant",
                        content=f"Action: {action}",
                        metadata={"turn": step.get("turn"), "demo": demo},
                    )
                )

            tool_lines = []
            action_history = flatten_content(step.get("action_history"))
            if action_history:
                tool_lines.append("Action history excerpt:\n" + _truncate(action_history, limit=1200))
            candidates = flatten_content(step.get("candidates"))
            if candidates:
                tool_lines.append("Candidate elements excerpt:\n" + _truncate(candidates, limit=1200))
            clean_html = flatten_content(step.get("clean_html"))
            if clean_html:
                tool_lines.append("DOM excerpt:\n" + _truncate(clean_html, limit=1200))
            viewport = flatten_content(step.get("viewport"))
            if viewport:
                tool_lines.append(f"Viewport: {viewport}")

            if tool_lines:
                turns.append(
                    Turn(
                        turn_id=f"tool_turn_{index:03d}",
                        role="tool",
                        content="\n\n".join(tool_lines).strip(),
                        metadata={
                            "turn": step.get("turn"),
                            "demo": demo,
                            "action_history_raw": step.get("action_history"),
                            "candidates_raw": step.get("candidates"),
                            "clean_html_raw": step.get("clean_html"),
                            "viewport": viewport,
                        },
                    )
                )

        metadata = build_trace_metadata(self.name, options, record)
        metadata.update(
            {
                "benchmark_schema": "weblinx_grouped",
                "dataset_id": payload.get("dataset_id", "McGill-NLP/WebLINX"),
                "demo": demo,
                "split": split,
                "step_count": len(steps),
                "trajectory_available": True,
            }
        )

        return Trace(
            trace_id=trace_id,
            goal=goal,
            stable_prefix=stable_prefix,
            turns=turns,
            expected_constraints=[],
            expected_next_step="",
            success_keywords=[],
            metadata=metadata,
        )
