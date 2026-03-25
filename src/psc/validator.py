from __future__ import annotations

from psc.types import Trace, ValidationResult
from psc.utils.text_diff import keyword_overlap, normalize_text


def validate_turn(trace: Trace, prompt: str, response: str, reference_response: str = "") -> ValidationResult:
    prompt_and_response = f"{prompt}\n{response}".lower()
    constraint_hits = 0
    for constraint in trace.expected_constraints:
        if normalize_text(constraint).lower() in prompt_and_response:
            constraint_hits += 1
    constraint_recall = constraint_hits / len(trace.expected_constraints) if trace.expected_constraints else 0.0

    target_text = reference_response or trace.expected_next_step
    action_consistency = max(
        keyword_overlap(target_text, response),
        keyword_overlap(trace.expected_next_step, response),
    )

    keyword_hits = 0
    for keyword in trace.success_keywords:
        if keyword.lower() in response.lower():
            keyword_hits += 1
    keyword_score = keyword_hits / len(trace.success_keywords) if trace.success_keywords else 0.0

    if trace.expected_constraints:
        task_success = constraint_recall >= 0.5 and max(action_consistency, keyword_score) >= 0.4
    else:
        task_success = max(action_consistency, keyword_score) >= 0.4
    return ValidationResult(
        constraint_recall=constraint_recall,
        action_consistency=max(action_consistency, keyword_score),
        task_success=task_success,
    )
