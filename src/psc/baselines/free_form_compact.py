from __future__ import annotations

from psc.llm.client import CompletionRequest
from psc.metrics.token_metrics import truncate_to_token_budget
from psc.prompt_layout import build_prompt_sections
from psc.types import MethodTurnOutput, Trace, Turn


class FreeFormCompactMethod:
    name = "free_form_compact"

    def __init__(
        self,
        trigger_history_turns: int,
        recent_tail_turns: int,
        free_form_max_lines: int,
        compacted_block_token_budget: int,
    ) -> None:
        self.trigger_history_turns = trigger_history_turns
        self.recent_tail_turns = recent_tail_turns
        self.free_form_max_lines = free_form_max_lines
        self.compacted_block_token_budget = compacted_block_token_budget
        self.summary_text = "No summary yet."

    def reset(self, trace: Trace) -> None:
        self.summary_text = "No summary yet."

    def prepare_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, client) -> tuple[str, object, bool, None]:
        compacted = False
        recent_turns = history_turns
        if len(history_turns) >= self.trigger_history_turns:
            older_turns = history_turns[:-self.recent_tail_turns] if self.recent_tail_turns < len(history_turns) else []
            recent_turns = history_turns[-self.recent_tail_turns :] if self.recent_tail_turns else []
            if older_turns:
                old_text = "\n".join(turn.content for turn in older_turns)
                raw_summary = client.summarize(
                    old_text,
                    max_lines=self.free_form_max_lines,
                    max_tokens=self.compacted_block_token_budget,
                )
                self.summary_text = truncate_to_token_budget(raw_summary, self.compacted_block_token_budget)
                compacted = True

        compact_block = truncate_to_token_budget(
            f"[FREE FORM SUMMARY]\n{self.summary_text}",
            self.compacted_block_token_budget,
        )
        sections = build_prompt_sections(
            trace.stable_prefix,
            compact_block,
            recent_turns,
            current_turn,
            cache_isolated=False,
        )
        return sections.as_text(), sections, compacted, None

    def run_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, client, reference_response: str) -> MethodTurnOutput:
        prompt, sections, compacted, compact_state = self.prepare_turn(trace, history_turns, current_turn, client)
        response = client.complete(
            CompletionRequest(
                prompt=prompt,
                method_name=self.name,
                trace_id=trace.trace_id,
                trace_goal=trace.goal,
                current_turn=current_turn.content,
                compact_state=None,
                reference_response=reference_response or trace.expected_next_step,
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
