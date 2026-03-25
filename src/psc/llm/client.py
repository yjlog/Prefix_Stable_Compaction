from __future__ import annotations

import hashlib
import os
import json
import time
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from psc.config import ModelConfig
from psc.llm.prompts import FREE_FORM_SUMMARY_INSTRUCTION
from psc.patch_ops import infer_next_step_from_text
from psc.types import CompactState
from psc.utils.text_diff import tokenize


@dataclass(slots=True)
class CompletionRequest:
    prompt: str
    method_name: str
    trace_id: str
    trace_goal: str
    current_turn: str
    compact_state: CompactState | None = None
    reference_response: str = ""


@dataclass(slots=True)
class CompletionResponse:
    text: str
    completion_tokens: int
    prompt_tokens: int | None = None
    cached_tokens: int | None = None
    latency_ms: float | None = None
    raw_response_id: str | None = None


class MockLLMClient:
    """Deterministic placeholder so the project runs without external APIs."""

    def summarize(self, text: str, max_lines: int = 12, max_tokens: int | None = None) -> str:
        # TODO: Replace this heuristic with a stronger local baseline for offline experiments.
        keep_prefixes = ("Goal:", "Constraint:", "Verified fact:", "Failed attempt:", "Executable detail:", "Next step:", "Ref:")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        selected = [line for line in lines if line.startswith(keep_prefixes)]
        if not selected:
            selected = lines[:max_lines]
        summary = "\n".join(selected[:max_lines])
        if max_tokens is None:
            return summary
        return " ".join(tokenize(summary)[:max_tokens]).strip()

    def complete(self, request: CompletionRequest) -> CompletionResponse:
        if "### SWE-BENCH SOLVER INSTRUCTION ###" in request.prompt:
            return self._complete_solver(request)

        next_step = ""
        if request.compact_state and request.compact_state.next_step:
            next_step = request.compact_state.next_step
        if not next_step:
            next_step = infer_next_step_from_text(request.prompt)
        if not next_step and request.reference_response:
            next_step = request.reference_response
        if not next_step:
            next_step = "continue with the best grounded next action"

        constraints: list[str] = []
        if request.compact_state:
            constraints = request.compact_state.constraints[:2]
        if not constraints:
            for line in request.prompt.splitlines():
                stripped = line.strip()
                if stripped.lower().startswith("constraint:"):
                    constraints.append(stripped.split(":", 1)[1].strip())
                elif stripped.startswith("- "):
                    constraints.append(stripped[2:])
                if len(constraints) >= 2:
                    break

        response_lines = [f"Planned action: {next_step}."]
        if constraints:
            response_lines.append("Constraints to preserve: " + "; ".join(constraints) + ".")
        response_lines.append(f"Reasoning anchor: {request.trace_goal}.")
        text = " ".join(response_lines)
        return CompletionResponse(text=text, completion_tokens=len(tokenize(text)))

    def _complete_solver(self, request: CompletionRequest) -> CompletionResponse:
        prompt_lower = request.prompt.lower()
        if "[tool:shell]" in prompt_lower:
            payload = {
                "assistant_message": "I inspected the repository state and I am stopping the smoke test here.",
                "action_type": "finish",
                "command": "",
                "patch": "",
                "final_summary": "Mock solver completed after one shell inspection step.",
            }
        else:
            payload = {
                "assistant_message": "I will inspect the repository state first.",
                "action_type": "shell",
                "command": "git status --short",
                "patch": "",
                "final_summary": "",
            }
        text = json.dumps(payload, ensure_ascii=False)
        return CompletionResponse(text=text, completion_tokens=len(tokenize(text)))


class OpenAICompatibleClient:
    """OpenAI Responses API client with basic OpenAI-compatible base URL support."""

    def __init__(self, settings: ModelConfig) -> None:
        load_dotenv()
        api_key = os.getenv(settings.api_key_env)
        if not api_key:
            raise ValueError(
                f"Missing API key. Set {settings.api_key_env} in the environment or in a local .env file."
            )

        base_url = os.getenv(settings.base_url_env) or None
        self.settings = settings
        self._validate_settings()
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=settings.timeout_seconds,
        )

    def summarize(self, text: str, max_lines: int = 12, max_tokens: int | None = None) -> str:
        prompt = "\n\n".join(
            [
                FREE_FORM_SUMMARY_INSTRUCTION,
                f"Target at most {max_lines} lines.",
                f"Hard requirement: keep the summary under roughly {max_tokens or 400} whitespace-delimited tokens.",
                "Conversation to summarize:",
                text,
            ]
        )
        response = self._create_response(
            prompt=prompt,
            cache_key_suffix="summary",
        )
        return response.text.strip()

    def complete(self, request: CompletionRequest) -> CompletionResponse:
        cache_key_suffix = f"{request.method_name}:{request.trace_id}"
        return self._create_response(
            prompt=request.prompt,
            cache_key_suffix=cache_key_suffix,
        )

    def _create_response(self, prompt: str, cache_key_suffix: str) -> CompletionResponse:
        started_at = time.perf_counter()
        kwargs: dict[str, Any] = {
            "model": self.settings.model_name,
            "input": prompt,
            "max_output_tokens": self.settings.generation.max_output_tokens,
            "prompt_cache_key": _build_prompt_cache_key(self.settings.cache.key_prefix, cache_key_suffix),
        }
        if self.settings.generation.temperature is not None:
            kwargs["temperature"] = self.settings.generation.temperature
        if self.settings.cache.retention:
            kwargs["prompt_cache_retention"] = self.settings.cache.retention
        if self.settings.reasoning.effort:
            kwargs["reasoning"] = {"effort": self.settings.reasoning.effort}

        response = self.client.responses.create(**kwargs)
        latency_ms = round((time.perf_counter() - started_at) * 1000, 2)
        usage = getattr(response, "usage", None)

        prompt_tokens = _get_usage_value(usage, "input_tokens", "prompt_tokens")
        completion_tokens = _get_usage_value(usage, "output_tokens", "completion_tokens") or len(tokenize(getattr(response, "output_text", "")))
        cached_tokens = _get_nested_usage_value(
            usage,
            ("input_tokens_details", "cached_tokens"),
            ("prompt_tokens_details", "cached_tokens"),
        )

        return CompletionResponse(
            text=(getattr(response, "output_text", "") or "").strip(),
            completion_tokens=completion_tokens,
            prompt_tokens=prompt_tokens,
            cached_tokens=cached_tokens,
            latency_ms=latency_ms,
            raw_response_id=getattr(response, "id", None),
        )

    def _validate_settings(self) -> None:
        model_name = self.settings.model_name
        temperature = self.settings.generation.temperature
        retention = self.settings.cache.retention
        reasoning_effort = self.settings.reasoning.effort

        if temperature is not None and model_name == "gpt-5-mini":
            raise ValueError(
                "gpt-5-mini does not support temperature in the current OpenAI API. Leave model.generation.temperature empty."
            )

        if retention == "24h" and model_name == "gpt-5-mini":
            raise ValueError(
                "gpt-5-mini does not currently support prompt_cache_retention=24h. Use in_memory instead."
            )

        if model_name == "gpt-5-mini" and reasoning_effort == "none":
            raise ValueError(
                "gpt-5-mini does not support reasoning.effort=none. Use minimal, low, medium, high, or xhigh."
            )


def _get_usage_value(usage: Any, *keys: str) -> int | None:
    if usage is None:
        return None
    for key in keys:
        value = getattr(usage, key, None)
        if value is None and isinstance(usage, dict):
            value = usage.get(key)
        if value is not None:
            return int(value)
    return None


def _get_nested_usage_value(usage: Any, *paths: tuple[str, str]) -> int | None:
    if usage is None:
        return None
    for outer_key, inner_key in paths:
        outer = getattr(usage, outer_key, None)
        if outer is None and isinstance(usage, dict):
            outer = usage.get(outer_key)
        if outer is None:
            continue
        value = getattr(outer, inner_key, None)
        if value is None and isinstance(outer, dict):
            value = outer.get(inner_key)
        if value is not None:
            return int(value)
    return None


def _build_prompt_cache_key(prefix: str, suffix: str) -> str:
    normalized_prefix = "".join(char for char in prefix if char.isalnum() or char in {"-", "_", ":"})[:24] or "psc"
    digest = hashlib.sha1(f"{normalized_prefix}:{suffix}".encode("utf-8")).hexdigest()[:32]
    return f"{normalized_prefix}:{digest}"


def build_client(settings: ModelConfig) -> MockLLMClient | OpenAICompatibleClient:
    if settings.provider == "mock":
        return MockLLMClient()
    if settings.provider == "openai":
        return OpenAICompatibleClient(settings)
    raise ValueError(f"Unsupported provider: {settings.provider}")
