from __future__ import annotations

from psc.llm.client import CompletionRequest
from psc.methods.psc_base import PSCBaseMethod
from psc.types import MethodTurnOutput, Trace, Turn


class PSCCacheMethod(PSCBaseMethod):
    name = "psc_cache"

    def run_turn(self, trace: Trace, history_turns: list[Turn], current_turn: Turn, client, reference_response: str) -> MethodTurnOutput:
        prompt, sections, compacted, compact_state = self.prepare_turn(
            trace,
            history_turns,
            current_turn,
            cache_isolated=True,
        )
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
