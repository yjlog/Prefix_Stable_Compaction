from __future__ import annotations

from psc.types import CompactState, PatchOperation


def _append_unique(items: list[str], value: str) -> None:
    if value and value not in items:
        items.append(value)


def apply_patches(state: CompactState, patches: list[PatchOperation]) -> CompactState:
    for patch in patches:
        if patch.op == "set_goal":
            state.goal = patch.value
        elif patch.op == "add_constraint":
            _append_unique(state.constraints, patch.value)
        elif patch.op == "add_verified_fact":
            _append_unique(state.verified_facts, patch.value)
        elif patch.op == "update_temporal_state":
            _append_unique(state.temporal_updates, patch.value)
        elif patch.op == "add_open_todo":
            _append_unique(state.open_todos, patch.value)
        elif patch.op == "close_todo":
            state.open_todos = [todo for todo in state.open_todos if todo != patch.value]
        elif patch.op == "append_failed_attempt":
            _append_unique(state.failed_attempts, patch.value)
        elif patch.op == "add_executable_detail":
            _append_unique(state.executable_details, patch.value)
        elif patch.op == "set_next_step":
            state.next_step = patch.value
        elif patch.op == "add_ref":
            _append_unique(state.refs, patch.value)
        elif patch.op == "drop_volatile_chunk":
            _append_unique(state.volatile_drops, patch.value)
    return state

