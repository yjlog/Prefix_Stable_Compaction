from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


Role = Literal["system", "user", "assistant", "tool"]
ContextLabel = Literal["durable", "episodic", "volatile"]


@dataclass(slots=True)
class Turn:
    turn_id: str
    role: Role
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Trace:
    trace_id: str
    goal: str
    stable_prefix: str
    turns: list[Turn]
    expected_constraints: list[str] = field(default_factory=list)
    expected_next_step: str = ""
    success_keywords: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CompactState:
    version: str = "v2"
    goal: str = ""
    constraints: list[str] = field(default_factory=list)
    verified_facts: list[str] = field(default_factory=list)
    temporal_updates: list[str] = field(default_factory=list)
    open_todos: list[str] = field(default_factory=list)
    failed_attempts: list[str] = field(default_factory=list)
    executable_details: list[str] = field(default_factory=list)
    next_step: str = ""
    refs: list[str] = field(default_factory=list)
    volatile_drops: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PatchOperation:
    op: str
    value: str
    target: str | None = None


@dataclass(slots=True)
class PromptSections:
    stable_prefix: str
    compacted_state_block: str
    recent_raw_tail: str
    current_user_turn: str
    cache_isolated: bool = False

    def as_text(self) -> str:
        compact_label = "CACHE-ISOLATED COMPACTED STATE BLOCK" if self.cache_isolated else "COMPACTED STATE BLOCK"
        return "\n\n".join(
            [
                "### STABLE PREFIX ###",
                self.stable_prefix.strip(),
                f"### {compact_label} ###",
                self.compacted_state_block.strip(),
                "### RECENT RAW TAIL ###",
                self.recent_raw_tail.strip(),
                "### CURRENT USER TURN ###",
                self.current_user_turn.strip(),
            ]
        ).strip()


@dataclass(slots=True)
class Usage:
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: float = 0.0


@dataclass(slots=True)
class ValidationResult:
    constraint_recall: float
    action_consistency: float
    task_success: bool


@dataclass(slots=True)
class MethodTurnOutput:
    prompt: str
    sections: PromptSections
    response: str
    compacted: bool
    compact_state: CompactState | None = None
    api_response: object | None = None


@dataclass(slots=True)
class TurnResult:
    turn_id: str
    prompt: str
    response: str
    compacted: bool
    usage: Usage
    prefix_stability: float
    prefix_drift: float
    validation: ValidationResult
    current_turn_role: Role = "user"
    reference_response: str = ""


@dataclass(slots=True)
class TraceSummary:
    method_name: str
    trace_id: str
    task_success: bool
    compact_count: int
    total_prompt_tokens: int
    total_cached_tokens: int
    cache_hit_ratio: float
    avg_latency_ms: float
    prefix_stability: float
    prefix_drift: float
    post_compact_cache_recovery: float
    constraint_recall: float
    action_consistency: float


@dataclass(slots=True)
class TraceResult:
    method_name: str
    trace_id: str
    turns: list[TurnResult]
    summary: TraceSummary
    final_state: CompactState | None = None
