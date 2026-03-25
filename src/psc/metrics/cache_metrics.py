from __future__ import annotations

from psc.metrics.token_metrics import count_tokens
from psc.types import PromptSections
from psc.utils.text_diff import longest_common_prefix_ratio, longest_common_prefix_tokens


def estimate_cached_tokens(
    previous_prompt: str,
    current_prompt: str,
    *,
    method_name: str,
    previous_sections: PromptSections | None = None,
    current_sections: PromptSections | None = None,
) -> int:
    if not previous_prompt:
        return 0
    prompt_tokens = count_tokens(current_prompt)
    if method_name != "psc_cache" or previous_sections is None or current_sections is None:
        return min(longest_common_prefix_tokens(previous_prompt, current_prompt), prompt_tokens)

    # TODO: Replace this segmented approximation with provider-reported cached token usage.
    stable_tokens = longest_common_prefix_tokens(previous_sections.stable_prefix, current_sections.stable_prefix)
    compact_tokens = longest_common_prefix_tokens(previous_sections.compacted_state_block, current_sections.compacted_state_block)
    return min(stable_tokens + compact_tokens, prompt_tokens)


def prefix_stability(previous_prompt: str, current_prompt: str) -> float:
    return longest_common_prefix_ratio(previous_prompt, current_prompt)


def prefix_drift(previous_prompt: str, current_prompt: str) -> float:
    return 1.0 - prefix_stability(previous_prompt, current_prompt)


def estimate_latency_ms(prompt_tokens: int, cached_tokens: int, compacted: bool) -> float:
    uncached_tokens = max(prompt_tokens - cached_tokens, 0)
    compact_penalty = 18.0 if compacted else 0.0
    return round(40.0 + uncached_tokens * 1.6 + compact_penalty, 2)
