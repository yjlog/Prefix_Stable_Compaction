from __future__ import annotations

from psc.types import TraceResult, TraceSummary, TurnResult


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def summarize_trace(method_name: str, trace_id: str, turns: list[TurnResult]) -> TraceSummary:
    total_prompt_tokens = sum(turn.usage.prompt_tokens for turn in turns)
    total_cached_tokens = sum(turn.usage.cached_tokens for turn in turns)
    compact_count = sum(1 for turn in turns if turn.compacted)
    cache_hit_ratio = (total_cached_tokens / total_prompt_tokens) if total_prompt_tokens else 0.0
    avg_latency_ms = _avg([turn.usage.latency_ms for turn in turns])
    prefix_stability = _avg([turn.prefix_stability for turn in turns[1:]])
    prefix_drift = _avg([turn.prefix_drift for turn in turns[1:]])
    constraint_recall = _avg([turn.validation.constraint_recall for turn in turns])
    action_consistency = _avg([turn.validation.action_consistency for turn in turns])
    task_success = turns[-1].validation.task_success if turns else False

    recovery_scores: list[float] = []
    for index, turn in enumerate(turns[:-1]):
        if turn.compacted:
            next_turn = turns[index + 1]
            hit_ratio = next_turn.usage.cached_tokens / next_turn.usage.prompt_tokens if next_turn.usage.prompt_tokens else 0.0
            recovery_scores.append(hit_ratio)

    return TraceSummary(
        method_name=method_name,
        trace_id=trace_id,
        task_success=task_success,
        compact_count=compact_count,
        total_prompt_tokens=total_prompt_tokens,
        total_cached_tokens=total_cached_tokens,
        cache_hit_ratio=cache_hit_ratio,
        avg_latency_ms=avg_latency_ms,
        prefix_stability=prefix_stability,
        prefix_drift=prefix_drift,
        post_compact_cache_recovery=_avg(recovery_scores),
        constraint_recall=constraint_recall,
        action_consistency=action_consistency,
    )


def summarize_results(results: list[TraceResult]) -> list[dict[str, float | int | str | bool]]:
    rows: list[dict[str, float | int | str | bool]] = []
    for result in results:
        rows.append(
            {
                "method_name": result.summary.method_name,
                "trace_id": result.summary.trace_id,
                "task_success": result.summary.task_success,
                "compact_count": result.summary.compact_count,
                "total_prompt_tokens": result.summary.total_prompt_tokens,
                "total_cached_tokens": result.summary.total_cached_tokens,
                "cache_hit_ratio": round(result.summary.cache_hit_ratio, 4),
                "avg_latency_ms": round(result.summary.avg_latency_ms, 2),
                "prefix_stability": round(result.summary.prefix_stability, 4),
                "prefix_drift": round(result.summary.prefix_drift, 4),
                "post_compact_cache_recovery": round(result.summary.post_compact_cache_recovery, 4),
                "constraint_recall": round(result.summary.constraint_recall, 4),
                "action_consistency": round(result.summary.action_consistency, 4),
            }
        )
    return rows
