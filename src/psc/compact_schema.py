from __future__ import annotations

from psc.metrics.token_metrics import count_tokens, truncate_to_token_budget
from psc.types import CompactState, Trace


def make_initial_state(trace: Trace) -> CompactState:
    return CompactState(goal=trace.goal)


def _render_list(items: list[str]) -> str:
    if not items:
        return "- (none)"
    return "\n".join(f"- {item}" for item in items)


def _render_state(state: CompactState) -> str:
    return "\n".join(
        [
            f"[COMPACT STATE {state.version}]",
            "Goal:",
            state.goal or "- (none)",
            "Constraints:",
            _render_list(state.constraints),
            "Verified Facts:",
            _render_list(state.verified_facts),
            "Temporal Updates:",
            _render_list(state.temporal_updates),
            "Open TODOs:",
            _render_list(state.open_todos),
            "Failed Attempts / Forbidden Paths:",
            _render_list(state.failed_attempts),
            "Executable Details:",
            _render_list(state.executable_details),
            "Next Step:",
            state.next_step or "- (none)",
            "Refs:",
            _render_list(state.refs),
        ]
    )


def render_compact_state(
    state: CompactState,
    *,
    token_budget: int | None = None,
    max_items_per_section: int = 6,
) -> str:
    if token_budget is None:
        return _render_state(state)

    budgeted_state = CompactState(version=state.version, goal=state.goal, next_step=state.next_step)
    section_order = [
        "constraints",
        "verified_facts",
        "open_todos",
        "failed_attempts",
        "executable_details",
        "temporal_updates",
        "refs",
    ]
    source_items = {
        "constraints": state.constraints,
        "verified_facts": state.verified_facts,
        "open_todos": state.open_todos,
        "failed_attempts": state.failed_attempts,
        "executable_details": state.executable_details,
        "temporal_updates": state.temporal_updates,
        "refs": state.refs,
    }

    for section_name in section_order:
        selected: list[str] = []
        candidates = source_items[section_name][-max_items_per_section:]
        for candidate in reversed(candidates):
            selected.insert(0, candidate)
            setattr(budgeted_state, section_name, selected.copy())
            if count_tokens(_render_state(budgeted_state)) > token_budget:
                selected.pop(0)
                setattr(budgeted_state, section_name, selected.copy())
        setattr(budgeted_state, section_name, selected)

    rendered = _render_state(budgeted_state)
    if count_tokens(rendered) <= token_budget:
        return rendered
    return truncate_to_token_budget(rendered, token_budget)
