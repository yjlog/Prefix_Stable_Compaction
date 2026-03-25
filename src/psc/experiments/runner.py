from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import NamedTuple

from psc.baselines.free_form_compact import FreeFormCompactMethod
from psc.baselines.no_compact import NoCompactMethod
from psc.config import ExperimentConfig
from psc.experiments.compare import build_comparison_rows
from psc.experiments.evaluator import evaluate_turn
from psc.llm.client import build_client
from psc.methods.psc_base import PSCBaseMethod
from psc.methods.psc_cache import PSCCacheMethod
from psc.metrics.cache_metrics import estimate_cached_tokens, estimate_latency_ms, prefix_drift, prefix_stability
from psc.metrics.token_metrics import count_tokens
from psc.metrics.trace_metrics import summarize_results, summarize_trace
from psc.trace_loader import load_traces
from psc.types import Trace, TraceResult, Turn, TurnResult, Usage
from psc.utils.io import ensure_dir, write_json, write_text
from psc.utils.logging import get_logger


METHOD_REGISTRY = {
    "no_compact": lambda config: NoCompactMethod(config.compaction.recent_tail_turns),
    "free_form_compact": lambda config: FreeFormCompactMethod(
        config.compaction.trigger_history_turns,
        config.compaction.recent_tail_turns,
        config.compaction.free_form_max_lines,
        config.compaction.compacted_block_token_budget,
    ),
    "psc_base": lambda config: PSCBaseMethod(
        config.compaction.trigger_history_turns,
        config.compaction.recent_tail_turns,
        config.compaction.compacted_block_token_budget,
        config.compaction.compact_state_max_items_per_section,
    ),
    "psc_cache": lambda config: PSCCacheMethod(
        config.compaction.trigger_history_turns,
        config.compaction.recent_tail_turns,
        config.compaction.compacted_block_token_budget,
        config.compaction.compact_state_max_items_per_section,
    ),
}


class GenerationCheckpoint(NamedTuple):
    target_turn_id: str
    history_turns: list[Turn]
    current_turn: Turn
    reference_response: str


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, project_root: Path) -> None:
        self.config = config
        self.project_root = project_root
        self.logger = get_logger("psc.runner", config.logging.level)
        self.client = build_client(config.model)

    def _build_method(self, method_name: str):
        if method_name not in METHOD_REGISTRY:
            raise KeyError(f"Unknown method: {method_name}")
        return METHOD_REGISTRY[method_name](self.config)

    def _iter_generation_checkpoints(self, trace: Trace) -> list[GenerationCheckpoint]:
        if trace.metadata.get("collector", {}).get("collector_name"):
            checkpoints: list[GenerationCheckpoint] = []
            for index, turn in enumerate(trace.turns):
                if turn.role != "assistant":
                    continue
                trigger_index = index - 1
                while trigger_index >= 0 and trace.turns[trigger_index].role == "assistant":
                    trigger_index -= 1
                if trigger_index < 0:
                    continue
                checkpoints.append(
                    GenerationCheckpoint(
                        target_turn_id=turn.turn_id,
                        history_turns=trace.turns[:trigger_index],
                        current_turn=trace.turns[trigger_index],
                        reference_response=turn.content,
                    )
                )
            return checkpoints

        checkpoints = []
        for index, turn in enumerate(trace.turns):
            if turn.role != "user":
                continue
            reference_response = ""
            if index + 1 < len(trace.turns) and trace.turns[index + 1].role == "assistant":
                reference_response = trace.turns[index + 1].content
            checkpoints.append(
                GenerationCheckpoint(
                    target_turn_id=turn.turn_id,
                    history_turns=trace.turns[:index],
                    current_turn=turn,
                    reference_response=reference_response,
                )
            )
        return checkpoints

    def run(self) -> dict[str, object]:
        traces = load_traces(self.config.resolve_data_dir(self.project_root))
        output_dir = ensure_dir(self.config.resolve_output_dir(self.project_root))
        all_results: list[TraceResult] = []

        for method_name in self.config.methods:
            method = self._build_method(method_name)
            self.logger.info("Running method=%s", method_name)
            for trace in traces:
                method.reset(trace)
                previous_prompt = ""
                previous_sections = None
                turn_results: list[TurnResult] = []
                final_state = None

                for checkpoint in self._iter_generation_checkpoints(trace):
                    output = method.run_turn(
                        trace,
                        checkpoint.history_turns,
                        checkpoint.current_turn,
                        self.client,
                        checkpoint.reference_response,
                    )
                    estimated_prompt_tokens = count_tokens(output.prompt)
                    estimated_cached_tokens = estimate_cached_tokens(
                        previous_prompt,
                        output.prompt,
                        method_name=method_name,
                        previous_sections=previous_sections,
                        current_sections=output.sections,
                    )
                    prompt_tokens = output.api_response.prompt_tokens if output.api_response and output.api_response.prompt_tokens is not None else estimated_prompt_tokens
                    cached_tokens = output.api_response.cached_tokens if output.api_response and output.api_response.cached_tokens is not None else estimated_cached_tokens
                    completion_tokens = output.api_response.completion_tokens if output.api_response else count_tokens(output.response)
                    usage = Usage(
                        prompt_tokens=prompt_tokens,
                        cached_tokens=cached_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=(
                            output.api_response.latency_ms
                            if output.api_response and output.api_response.latency_ms is not None
                            else estimate_latency_ms(prompt_tokens, cached_tokens, output.compacted)
                        ),
                    )
                    validation = evaluate_turn(trace, output.prompt, output.response, checkpoint.reference_response)
                    turn_results.append(
                        TurnResult(
                            turn_id=checkpoint.target_turn_id,
                            prompt=output.prompt,
                            response=output.response,
                            compacted=output.compacted,
                            usage=usage,
                            prefix_stability=prefix_stability(previous_prompt, output.prompt),
                            prefix_drift=prefix_drift(previous_prompt, output.prompt),
                            validation=validation,
                            current_turn_role=checkpoint.current_turn.role,
                            reference_response=checkpoint.reference_response,
                        )
                    )
                    previous_prompt = output.prompt
                    previous_sections = output.sections
                    final_state = output.compact_state

                summary = summarize_trace(method_name, trace.trace_id, turn_results)
                trace_result = TraceResult(
                    method_name=method_name,
                    trace_id=trace.trace_id,
                    turns=turn_results,
                    summary=summary,
                    final_state=final_state,
                )
                all_results.append(trace_result)

                result_payload = {
                    "method_name": method_name,
                    "trace_id": trace.trace_id,
                    "summary": asdict(summary),
                    "turns": [asdict(turn_result) for turn_result in turn_results],
                    "final_state": asdict(final_state) if final_state else None,
                }
                write_json(output_dir / f"{method_name}_{trace.trace_id}.json", result_payload)
                if self.config.logging.write_prompts:
                    prompt_dump = "\n\n".join(
                        f"[{turn.turn_id}]\nPROMPT\n{turn.prompt}\n\nRESPONSE\n{turn.response}" for turn in turn_results
                    )
                    write_text(output_dir / f"{method_name}_{trace.trace_id}_prompts.txt", prompt_dump)

        result_rows = summarize_results(all_results)
        comparison_rows = build_comparison_rows(all_results)
        bundle = {
            "experiment_name": self.config.experiment_name,
            "results": result_rows,
            "comparison": comparison_rows,
        }
        write_json(output_dir / f"{self.config.experiment_name}_results.json", bundle)
        return bundle
