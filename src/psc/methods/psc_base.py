from __future__ import annotations

from psc.compact_schema import make_initial_state, render_compact_state
from psc.llm.client import CompletionRequest
from psc.merger import apply_patches
from psc.patch_ops import infer_patches
from psc.prompt_layout import build_prompt_sections
from psc.types import CompactState, MethodTurnOutput, Trace, Turn


class PSCBaseMethod:
    name = "psc_base"

    def __init__(
        self,
        trigger_history_turns: int,
        recent_tail_turns: int,
        compacted_block_token_budget: int,
        compact_state_max_items_per_section: int,
    ) -> None:
        self.trigger_history_turns = trigger_history_turns
        self.recent_tail_turns = recent_tail_turns
        self.compacted_block_token_budget = compacted_block_token_budget
        self.compact_state_max_items_per_section = compact_state_max_items_per_section
        self.state = CompactState()
        self.compacted_until = 0

    def reset(self, trace: Trace) -> None:
        self.state = make_initial_state(trace)
        self.compacted_until = 0

    def _maybe_compact(self, history_turns: list[Turn]) -> bool:
        compact_limit = len(history_turns) - self.recent_tail_turns
        if len(history_turns) < self.trigger_history_turns or compact_limit <= self.compacted_until:
            return False
        turns_to_compact = history_turns[self.compacted_until:compact_limit]
        patches = infer_patches(turns_to_compact)
        apply_patches(self.state, patches)
        self.compacted_until = compact_limit
        return bool(turns_to_compact)

    def prepare_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, *, cache_isolated: bool = False) -> tuple[str, object, bool, CompactState]:
        compacted = self._maybe_compact(history_turns)
        recent_turns = history_turns[self.compacted_until :]
        compact_block = render_compact_state(
            self.state,
            token_budget=self.compacted_block_token_budget,
            max_items_per_section=self.compact_state_max_items_per_section,
        )
        sections = build_prompt_sections(
            trace.stable_prefix,
            compact_block,
            recent_turns,
            current_turn,
            cache_isolated=cache_isolated,
        )
        return sections.as_text(), sections, compacted, self.state

    def run_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, client, reference_response: str) -> MethodTurnOutput:
        prompt, sections, compacted, compact_state = self.prepare_turn(trace, history_turns, current_turn)
        response = client.complete(
            CompletionRequest(
                prompt=prompt,
                method_name=self.name,
                trace_id=trace.trace_id,
                trace_goal=trace.goal,
                current_turn=current_turn.content,
                compact_state=compact_state,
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
