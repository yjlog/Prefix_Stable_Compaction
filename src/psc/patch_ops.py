from __future__ import annotations

import re

from psc.context_classifier import classify_turn
from psc.types import PatchOperation, Turn


LABELED_PREFIX_TO_OP = {
    "goal": "set_goal",
    "objective": "set_goal",
    "task": "set_goal",
    "constraint": "add_constraint",
    "requirement": "add_constraint",
    "verified fact": "add_verified_fact",
    "fact": "add_verified_fact",
    "finding": "add_verified_fact",
    "todo": "add_open_todo",
    "open todo": "add_open_todo",
    "failed attempt": "append_failed_attempt",
    "forbidden path": "append_failed_attempt",
    "executable detail": "add_executable_detail",
    "implementation detail": "add_executable_detail",
    "next step": "set_next_step",
    "plan": "set_next_step",
    "ref": "add_ref",
    "reference": "add_ref",
    "update": "update_temporal_state",
    "summary": "update_temporal_state",
    "retrieval summary": "update_temporal_state",
    "debug summary": "update_temporal_state",
    "temporary log": "drop_volatile_chunk",
    "tool output": "drop_volatile_chunk",
}

GOAL_CUES = ("goal is", "objective is", "task is to", "the goal is")
CONSTRAINT_CUES = ("must ", "must not", "should not", "do not", "cannot", "keep ", "preserve ", "without changing", "remain unchanged", "avoid ")
FAILED_ATTEMPT_CUES = ("failed", "didn't work", "did not work", "broke", "regressed", "attempted", "tried", "caused a regression")
TODO_CUES = ("todo", "remaining", "still need", "need to check", "follow up", "open question")
NEXT_STEP_CUES = ("next", "we should", "i will", "plan is to", "recommended action", "the fix is to", "action is to")
VERIFIED_FACT_CUES = ("verified", "confirmed", "we found", "it turns out", "root cause", "only file", "in scope", "already exists")
VOLATILE_CUES = ("traceback", "stack trace", "stderr", "stdout", "temporary log", "tool output", "repeated output", "fixture list", "search snippets")


def add_verified_fact(value: str) -> PatchOperation:
    return PatchOperation(op="add_verified_fact", value=value)


def update_temporal_state(value: str) -> PatchOperation:
    return PatchOperation(op="update_temporal_state", value=value)


def close_todo(value: str) -> PatchOperation:
    return PatchOperation(op="close_todo", value=value)


def append_failed_attempt(value: str) -> PatchOperation:
    return PatchOperation(op="append_failed_attempt", value=value)


def add_executable_detail(value: str) -> PatchOperation:
    return PatchOperation(op="add_executable_detail", value=value)


def drop_volatile_chunk(value: str) -> PatchOperation:
    return PatchOperation(op="drop_volatile_chunk", value=value)


def set_goal(value: str) -> PatchOperation:
    return PatchOperation(op="set_goal", value=value)


def add_constraint(value: str) -> PatchOperation:
    return PatchOperation(op="add_constraint", value=value)


def add_open_todo(value: str) -> PatchOperation:
    return PatchOperation(op="add_open_todo", value=value)


def set_next_step(value: str) -> PatchOperation:
    return PatchOperation(op="set_next_step", value=value)


def add_ref(value: str) -> PatchOperation:
    return PatchOperation(op="add_ref", value=value)


def _build_operation(op_name: str, value: str) -> PatchOperation:
    builders = {
        "set_goal": set_goal,
        "add_constraint": add_constraint,
        "add_verified_fact": add_verified_fact,
        "add_open_todo": add_open_todo,
        "append_failed_attempt": append_failed_attempt,
        "add_executable_detail": add_executable_detail,
        "set_next_step": set_next_step,
        "add_ref": add_ref,
        "update_temporal_state": update_temporal_state,
        "drop_volatile_chunk": drop_volatile_chunk,
    }
    return builders[op_name](value)


def _split_candidate_units(text: str) -> list[str]:
    units: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip().lstrip("-*0123456789. ").strip()
        if not line:
            continue
        line = re.sub(r"\s+", " ", line)
        parts = re.split(r";\s+|(?<=[.!?])\s+(?=[A-Z])", line)
        for part in parts:
            cleaned = part.strip()
            if cleaned:
                units.append(cleaned)
    return units


def _parse_labeled_span(span: str) -> list[PatchOperation]:
    match = re.match(r"^(?P<label>[A-Za-z ]+)\s*:\s*(?P<value>.+)$", span)
    if not match:
        return []
    label = match.group("label").strip().lower()
    value = match.group("value").strip()
    op_name = LABELED_PREFIX_TO_OP.get(label)
    if not op_name:
        return []
    return [_build_operation(op_name, value)]


def _looks_like_ref(span: str) -> bool:
    lower = span.lower()
    return bool(re.search(r"https?://|[A-Za-z0-9_./-]+\.[a-z]{2,4}:\d+", span)) or "reference" in lower or lower.startswith("ref ")


def _looks_like_executable_detail(span: str) -> bool:
    lower = span.lower()
    file_like = re.search(r"[A-Za-z0-9_./-]+\.(py|ts|js|json|yaml|yml|md)(:\d+)?", span)
    code_like = re.search(r"\b(line \d+|function |class |schema|endpoint|api|column |table )", lower)
    return bool(file_like or code_like)


def _infer_semantic_patches(span: str, label_hint: str) -> list[PatchOperation]:
    lower = span.lower()

    if label_hint == "volatile" or any(cue in lower for cue in VOLATILE_CUES):
        return [drop_volatile_chunk(span)]

    operations: list[PatchOperation] = []

    if lower.startswith(("goal ", "objective ", "task ")) or any(cue in lower for cue in GOAL_CUES):
        operations.append(set_goal(span))
    if any(cue in lower for cue in CONSTRAINT_CUES):
        operations.append(add_constraint(span))
    if any(cue in lower for cue in FAILED_ATTEMPT_CUES):
        operations.append(append_failed_attempt(span))
    if any(cue in lower for cue in TODO_CUES):
        operations.append(add_open_todo(span))
    if any(cue in lower for cue in NEXT_STEP_CUES):
        operations.append(set_next_step(span))
    if _looks_like_executable_detail(span):
        operations.append(add_executable_detail(span))
    if _looks_like_ref(span):
        operations.append(add_ref(span))
    if any(cue in lower for cue in VERIFIED_FACT_CUES):
        operations.append(add_verified_fact(span))

    if operations:
        return operations

    if label_hint == "durable":
        durable_ops = []
        if _looks_like_executable_detail(span):
            durable_ops.append(add_executable_detail(span))
        if not durable_ops:
            durable_ops.append(add_verified_fact(span))
        return durable_ops

    return [update_temporal_state(span)]


def infer_patches(turns: list[Turn]) -> list[PatchOperation]:
    patches: list[PatchOperation] = []
    for turn in turns:
        label = classify_turn(turn)
        units = _split_candidate_units(turn.content) or [turn.content.strip()]
        if label == "volatile":
            for unit in units:
                patches.append(drop_volatile_chunk(unit))
            continue

        for unit in units:
            labeled_ops = _parse_labeled_span(unit)
            if labeled_ops:
                patches.extend(labeled_ops)
                continue
            patches.extend(_infer_semantic_patches(unit, label))
    return patches


def infer_next_step_from_text(text: str) -> str:
    units = _split_candidate_units(text)
    for unit in units:
        labeled_ops = _parse_labeled_span(unit)
        for operation in labeled_ops:
            if operation.op == "set_next_step":
                return operation.value
    for unit in units:
        lower = unit.lower()
        if any(cue in lower for cue in NEXT_STEP_CUES):
            return unit
    return ""
