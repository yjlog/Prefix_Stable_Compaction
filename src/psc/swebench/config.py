from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from psc.config import CompactionConfig, LoggingConfig, ModelConfig, load_config


@dataclass(slots=True)
class WorkspaceConfig:
    seed_data_dir: str = "data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test"
    collected_runs_dir: str = "data/benchmarks/swe_bench/collected_runs"
    repo_cache_dir: str = "data/benchmarks/swe_bench/repo_cache"
    workspaces_dir: str = "data/benchmarks/swe_bench/workspaces"


@dataclass(slots=True)
class SolverLoopConfig:
    method_name: str = "psc_cache"
    methods: list[str] = field(default_factory=list)
    instance_limit: int = 10
    instance_ids: list[str] = field(default_factory=list)
    max_steps: int = 8
    max_patch_chars: int = 24000
    read_only_shell_prefixes: list[str] = field(
        default_factory=lambda: [
            "git status",
            "git diff",
            "git grep",
            "git show",
            "git log",
            "rg ",
            "rg",
            "ls",
            "dir",
            "Get-ChildItem",
            "Get-Content",
            "cat ",
            "sed ",
            "python -m pytest",
            "pytest ",
        ]
    )

    @property
    def method_names(self) -> list[str]:
        return self.methods or [self.method_name]


@dataclass(slots=True)
class EvaluationConfig:
    enable_local_tests: bool = True
    enable_official_harness: bool = False
    official_dataset_name: str = "princeton-nlp/SWE-bench"
    split: str = "test"
    max_workers: int = 1
    cache_level: str = "env"
    clean: bool = True
    timeout_seconds: int = 1800


@dataclass(slots=True)
class SWEBenchRunConfig:
    run_name: str = "swe_bench_small"
    output_dir: str = "outputs/swe_bench"
    workspace: WorkspaceConfig = field(default_factory=WorkspaceConfig)
    solver: SolverLoopConfig = field(default_factory=SolverLoopConfig)
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    compaction: CompactionConfig = field(default_factory=CompactionConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    def resolve_output_dir(self, root: Path) -> Path:
        return (root / self.output_dir).resolve()


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_swebench_run_config(path: str | Path) -> SWEBenchRunConfig:
    base = load_config(path)
    raw = _load_yaml(Path(path))
    return SWEBenchRunConfig(
        run_name=raw.get("run_name", raw.get("experiment_name", "swe_bench_small")),
        output_dir=raw.get("output_dir", "outputs/swe_bench"),
        workspace=WorkspaceConfig(**raw.get("workspace", {})),
        solver=SolverLoopConfig(**raw.get("solver", {})),
        evaluation=EvaluationConfig(**raw.get("evaluation", {})),
        model=base.model,
        compaction=base.compaction,
        logging=base.logging,
    )
