from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.common import build_trace_metadata, flatten_content
from psc.types import Trace, Turn


def _slugify(value: str, *, max_length: int = 120) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", value).strip("._-")
    return slug[:max_length] or "agent_reward_bench_trace"


def _truncate(text: str, *, limit: int = 1600) -> str:
    normalized = text.strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3].rstrip() + "..."


def _format_stats(stats: dict[str, Any]) -> str:
    pieces: list[str] = []
    for key in ("input_tokens", "output_tokens", "n_retry_llm", "n_retry", "cost"):
        value = stats.get(key)
        if value in (None, "", []):
            continue
        pieces.append(f"{key}={value}")
    return ", ".join(pieces)


class AgentRewardBenchAdapter:
    name = "agent_reward_bench"

    def adapt_record(self, record: RawRecord, options: AdapterOptions) -> Trace:
        payload = record.payload
        benchmark = flatten_content(payload.get("benchmark")) or "agent_reward_bench"
        agent = flatten_content(payload.get("agent"))
        model = flatten_content(payload.get("model"))
        experiment = flatten_content(payload.get("experiment"))
        goal = flatten_content(payload.get("goal")) or "Solve the benchmark task."
        steps = payload.get("steps") or []

        trace_id = _slugify(f"arb_{benchmark}_{Path(record.source_path).parent.name}_{record.source_path.stem}")
        system_messages = []
        if steps:
            chat_messages = steps[0].get("chat_messages") or []
            system_messages = [flatten_content(message.get("content")) for message in chat_messages if message.get("role") == "system"]

        stable_prefix_parts = [options.default_stable_prefix.strip()] if options.default_stable_prefix else []
        stable_prefix_parts.extend(
            part
            for part in [
                "You are replaying an AgentRewardBench trajectory for PSC experiments.",
                f"Benchmark: {benchmark}" if benchmark else "",
                f"Agent: {agent}" if agent else "",
                f"Model: {model}" if model else "",
                f"Experiment: {experiment}" if experiment else "",
                *[message for message in system_messages if message],
            ]
            if part
        )
        stable_prefix = "\n\n".join(stable_prefix_parts).strip() or "You are replaying an AgentRewardBench trajectory."

        turns: list[Turn] = [
            Turn(
                turn_id="user_goal",
                role="user",
                content=goal,
                metadata={"source_field": "goal"},
            )
        ]

        for index, step in enumerate(steps, start=1):
            reasoning = flatten_content(step.get("reasoning"))
            action = flatten_content(step.get("action"))
            assistant_lines = [line for line in [reasoning, f"Action: {action}" if action else ""] if line]
            if assistant_lines:
                turns.append(
                    Turn(
                        turn_id=f"assistant_step_{index:03d}",
                        role="assistant",
                        content="\n".join(assistant_lines).strip(),
                        metadata={
                            "step_index": step.get("num", index - 1),
                            "action": action,
                        },
                    )
                )

            observation_lines = []
            url = flatten_content(step.get("url"))
            if url:
                observation_lines.append(f"URL: {url}")
            open_pages = [flatten_content(item) for item in step.get("open_pages_urls", []) if flatten_content(item)]
            if open_pages:
                observation_lines.append("Open pages: " + ", ".join(open_pages[:4]))
            focused_element = flatten_content(step.get("focused_element"))
            if focused_element:
                observation_lines.append(f"Focused element: {focused_element}")
            last_action_error = flatten_content(step.get("last_action_error"))
            if last_action_error:
                observation_lines.append(f"Last action error: {last_action_error}")
            stats = step.get("stats") or {}
            if isinstance(stats, dict):
                stats_text = _format_stats(stats)
                if stats_text:
                    observation_lines.append(f"Stats: {stats_text}")
            axtree_source = flatten_content(step.get("axtree_pruned")) or flatten_content(step.get("axtree"))
            if axtree_source:
                observation_lines.append("AXTree excerpt:\n" + _truncate(axtree_source))

            if observation_lines:
                turns.append(
                    Turn(
                        turn_id=f"tool_step_{index:03d}",
                        role="tool",
                        content="\n".join(observation_lines).strip(),
                        metadata={
                            "step_index": step.get("num", index - 1),
                            "url": url,
                            "open_pages_urls": step.get("open_pages_urls", []),
                            "focused_element": focused_element,
                            "last_action_error": last_action_error,
                            "stats": stats,
                            "screenshot_path": flatten_content(step.get("screenshot_path")),
                            "chat_messages": step.get("chat_messages", []),
                            "bounding_boxes": step.get("bounding_boxes"),
                            "extra_element_properties": step.get("extra_element_properties"),
                            "axtree_raw": step.get("axtree"),
                            "axtree_pruned_raw": step.get("axtree_pruned"),
                        },
                    )
                )

        metadata = build_trace_metadata(self.name, options, record)
        metadata.update(
            {
                "benchmark_schema": "agent_reward_bench",
                "trace_id_source": trace_id,
                "benchmark": benchmark,
                "agent": agent,
                "model": model,
                "experiment": experiment,
                "valid": payload.get("valid"),
                "seed": payload.get("seed"),
                "model_args": payload.get("model_args"),
                "flags": payload.get("flags"),
                "summary_info": payload.get("summary_info"),
                "package_version": payload.get("package_version"),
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
