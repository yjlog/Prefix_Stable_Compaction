from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class GenerationConfig:
    max_output_tokens: int = 400
    temperature: float | None = None


@dataclass(slots=True)
class ReasoningConfig:
    effort: str | None = None


@dataclass(slots=True)
class CacheConfig:
    key_prefix: str = "psc"
    retention: str | None = "in_memory"


@dataclass(slots=True)
class ModelConfig:
    provider: str = "openai"
    model_name: str = "gpt-5-mini"
    api_key_env: str = "OPENAI_API_KEY"
    base_url_env: str = "OPENAI_BASE_URL"
    timeout_seconds: float = 60.0
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    reasoning: ReasoningConfig = field(default_factory=ReasoningConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)


@dataclass(slots=True)
class CompactionConfig:
    trigger_history_turns: int = 4
    recent_tail_turns: int = 2
    free_form_max_lines: int = 12
    compacted_block_token_budget: int = 400
    compact_state_max_items_per_section: int = 6


@dataclass(slots=True)
class LoggingConfig:
    level: str = "INFO"
    write_prompts: bool = True


@dataclass(slots=True)
class ExperimentConfig:
    experiment_name: str = "default"
    data_dir: str = "data/mock_traces"
    output_dir: str = "outputs"
    methods: list[str] = field(default_factory=lambda: ["no_compact", "free_form_compact", "psc_base", "psc_cache"])
    model: ModelConfig = field(default_factory=ModelConfig)
    compaction: CompactionConfig = field(default_factory=CompactionConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    def resolve_data_dir(self, root: Path) -> Path:
        return (root / self.data_dir).resolve()

    def resolve_output_dir(self, root: Path) -> Path:
        return (root / self.output_dir).resolve()


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_config(path: str | Path) -> ExperimentConfig:
    raw = _load_yaml(Path(path))
    model_raw = raw.get("model", {})
    generation_raw = model_raw.get("generation", {})
    reasoning_raw = model_raw.get("reasoning", {})
    cache_raw = model_raw.get("cache", {})

    if "max_output_tokens" in model_raw and "max_output_tokens" not in generation_raw:
        generation_raw["max_output_tokens"] = model_raw["max_output_tokens"]
    if "temperature" in model_raw and "temperature" not in generation_raw:
        generation_raw["temperature"] = model_raw["temperature"]
    if "reasoning_effort" in model_raw and "effort" not in reasoning_raw:
        reasoning_raw["effort"] = model_raw["reasoning_effort"]
    if "prompt_cache_key_prefix" in model_raw and "key_prefix" not in cache_raw:
        cache_raw["key_prefix"] = model_raw["prompt_cache_key_prefix"]
    if "prompt_cache_retention" in model_raw and "retention" not in cache_raw:
        cache_raw["retention"] = model_raw["prompt_cache_retention"]

    model_kwargs = {
        key: value
        for key, value in model_raw.items()
        if key in {"provider", "model_name", "api_key_env", "base_url_env", "timeout_seconds"}
    }
    model_kwargs["generation"] = GenerationConfig(**generation_raw)
    model_kwargs["reasoning"] = ReasoningConfig(**reasoning_raw)
    model_kwargs["cache"] = CacheConfig(**cache_raw)

    return ExperimentConfig(
        experiment_name=raw.get("experiment_name", "default"),
        data_dir=raw.get("data_dir", "data/mock_traces"),
        output_dir=raw.get("output_dir", "outputs"),
        methods=list(raw.get("methods", ["no_compact", "free_form_compact", "psc_base", "psc_cache"])),
        model=ModelConfig(**model_kwargs),
        compaction=CompactionConfig(**raw.get("compaction", {})),
        logging=LoggingConfig(**raw.get("logging", {})),
    )
