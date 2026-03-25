from __future__ import annotations

from collections import defaultdict

from psc.types import TraceResult


def build_comparison_rows(results: list[TraceResult]) -> list[dict[str, str | float | bool]]:
    rows: list[dict[str, str | float | bool]] = []
    grouped: dict[str, list[TraceResult]] = defaultdict(list)
    for result in results:
        grouped[result.method_name].append(result)

    for method_name, method_results in grouped.items():
        summary_count = len(method_results)
        success_rate = sum(1 for result in method_results if result.summary.task_success) / summary_count if summary_count else 0.0
        avg_prompt_tokens = sum(result.summary.total_prompt_tokens for result in method_results) / summary_count if summary_count else 0.0
        avg_cached_tokens = sum(result.summary.total_cached_tokens for result in method_results) / summary_count if summary_count else 0.0
        avg_cache_hit_ratio = sum(result.summary.cache_hit_ratio for result in method_results) / summary_count if summary_count else 0.0
        avg_latency_ms = sum(result.summary.avg_latency_ms for result in method_results) / summary_count if summary_count else 0.0
        avg_prefix_stability = sum(result.summary.prefix_stability for result in method_results) / summary_count if summary_count else 0.0
        rows.append(
            {
                "method_name": method_name,
                "success_rate": round(success_rate, 4),
                "avg_prompt_tokens": round(avg_prompt_tokens, 2),
                "avg_cached_tokens": round(avg_cached_tokens, 2),
                "avg_cache_hit_ratio": round(avg_cache_hit_ratio, 4),
                "avg_latency_ms": round(avg_latency_ms, 2),
                "avg_prefix_stability": round(avg_prefix_stability, 4),
            }
        )
    return sorted(rows, key=lambda row: str(row["method_name"]))


def render_comparison_table(rows: list[dict[str, str | float | bool]]) -> str:
    headers = [
        "method_name",
        "success_rate",
        "avg_prompt_tokens",
        "avg_cached_tokens",
        "avg_cache_hit_ratio",
        "avg_latency_ms",
        "avg_prefix_stability",
    ]
    lines = [" | ".join(headers), " | ".join(["---"] * len(headers))]
    for row in rows:
        lines.append(" | ".join(str(row[header]) for header in headers))
    return "\n".join(lines)

