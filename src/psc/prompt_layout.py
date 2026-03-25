from __future__ import annotations

from psc.types import PromptSections, Turn


def _format_turn(turn: Turn) -> str:
    return f"[{turn.role.upper()} {turn.turn_id}] {turn.content.strip()}"


def build_prompt_sections(
    stable_prefix: str,
    compacted_state_block: str,
    recent_turns: list[Turn],
    current_user_turn: Turn,
    *,
    cache_isolated: bool = False,
) -> PromptSections:
    raw_tail = "\n".join(_format_turn(turn) for turn in recent_turns) if recent_turns else "(empty)"
    current_block = _format_turn(current_user_turn)
    return PromptSections(
        stable_prefix=stable_prefix.strip(),
        compacted_state_block=compacted_state_block.strip(),
        recent_raw_tail=raw_tail,
        current_user_turn=current_block,
        cache_isolated=cache_isolated,
    )

