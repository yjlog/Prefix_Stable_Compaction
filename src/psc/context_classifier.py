from __future__ import annotations

from psc.types import ContextLabel, Turn


DURABLE_MARKERS = (
    "goal:",
    "constraint:",
    "verified fact:",
    "todo:",
    "failed attempt:",
    "forbidden path:",
    "executable detail:",
    "next step:",
    "ref:",
)

EPISODIC_MARKERS = (
    "update:",
    "summary:",
    "retrieval summary:",
    "debug summary:",
)

VOLATILE_MARKERS = (
    "temporary log:",
    "traceback",
    "tool output:",
    "stdout",
    "stderr",
)


def classify_turn(turn: Turn) -> ContextLabel:
    # TODO: Replace marker matching with a stronger classifier once real traces are available.
    text = turn.content.lower()
    if turn.role == "tool" or any(marker in text for marker in VOLATILE_MARKERS):
        return "volatile"
    if any(marker in text for marker in DURABLE_MARKERS):
        return "durable"
    if any(marker in text for marker in EPISODIC_MARKERS):
        return "episodic"
    return "episodic"
