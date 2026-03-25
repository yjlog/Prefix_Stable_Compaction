from __future__ import annotations

from psc.llm.client import CompletionRequest
from psc.patch_ops import infer_next_step_from_text
from psc.prompt_layout import build_prompt_sections
from psc.types import MethodTurnOutput, Trace, Turn


class NoCompactMethod:
    name = "no_compact"

    def __init__(self, recent_tail_turns: int) -> None:
        self.recent_tail_turns = recent_tail_turns

    def reset(self, trace: Trace) -> None:
        return None

    def prepare_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn) -> tuple[str, object, bool, None]:
        compact_block = "[NO COMPACT]\nHistory is preserved in the raw tail."
        sections = build_prompt_sections(
            trace.stable_prefix,
            compact_block,
            history_turns,
            current_turn,
            cache_isolated=False,
        )
        return sections.as_text(), sections, False, None

    def run_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, client, reference_response: str) -> MethodTurnOutput:
        next_step = infer_next_step_from_text(current_turn.content) or trace.expected_next_step
        prompt, sections, compacted, compact_state = self.prepare_turn(trace, history_turns, current_turn)
        response = client.complete(
            CompletionRequest(
                prompt=prompt,
                method_name=self.name,
                trace_id=trace.trace_id,
                trace_goal=trace.goal,
                current_turn=current_turn.content,
                compact_state=None,
                reference_response=reference_response or next_step,
            )
        )
        return MethodTurnOutput(
            prompt=prompt,
            sections=sections,
            response=response.text,
            compacted=compacted,
            compact_state=compact_state,
            api_response=response,
        )
