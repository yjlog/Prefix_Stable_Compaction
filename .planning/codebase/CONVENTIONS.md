# Coding Conventions

**Analysis Date:** 2026-03-25

## Naming Patterns

**Files:**
- Use `snake_case.py` for Python modules under `src/psc/` and `scripts/`. Examples: `src/psc/trace_loader.py`, `src/psc/utils/logging.py`, `scripts/run_small_experiment.py`.
- Keep config filenames descriptive and scenario-specific. Examples: `configs/experiment_mock.yaml`, `configs/swe_bench_official_smoke.yaml`.

**Functions:**
- Use `snake_case` for functions and methods. Examples: `load_config()` in `src/psc/config.py`, `build_prompt_sections()` in `src/psc/prompt_layout.py`, `run_local_selected_tests()` in `src/psc/swebench/evaluation.py`.
- Prefix internal helpers with `_` when they are file-local implementation details. Examples: `_load_yaml()` in `src/psc/config.py`, `_extract_json_object()` in `src/psc/swebench/solver.py`, `_run()` in `src/psc/swebench/workspace.py`.

**Variables:**
- Use `snake_case` for locals and instance attributes. Favor descriptive names over abbreviations: `reference_response`, `compact_state_max_items_per_section`, `selected_tests`, `predictions_path`.
- Use uppercase names for module constants and registries. Examples: `METHOD_REGISTRY` in `src/psc/experiments/runner.py`, `ADAPTERS` in `src/psc/adapters/importer.py`, `FREE_FORM_SUMMARY_INSTRUCTION` in `src/psc/llm/prompts.py`.

**Types:**
- Use `PascalCase` for dataclasses and typed records. Examples: `ExperimentConfig` in `src/psc/config.py`, `TraceResult` in `src/psc/types.py`, `LocalEvaluationResult` in `src/psc/swebench/evaluation.py`.
- Use `Literal` aliases for constrained string domains when a small closed set exists. Examples: `Role` and `ContextLabel` in `src/psc/types.py`.

## Dataclass And Config Patterns

**Dataclasses:**
- Model structured state with `@dataclass(slots=True)` instead of loose dictionaries. This pattern is consistent in `src/psc/config.py`, `src/psc/types.py`, `src/psc/swebench/config.py`, `src/psc/swebench/evaluation.py`, and `src/psc/collectors/swe_bench.py`.
- Prefer nested dataclasses for configuration trees. `ExperimentConfig` in `src/psc/config.py` contains `ModelConfig`, `CompactionConfig`, and `LoggingConfig`. `SWEBenchRunConfig` in `src/psc/swebench/config.py` composes `WorkspaceConfig`, `SolverLoopConfig`, and `EvaluationConfig`.

**Config loading:**
- Keep YAML parsing centralized in loader functions. `load_config()` in `src/psc/config.py` and `load_swebench_run_config()` in `src/psc/swebench/config.py` are the canonical entry points.
- Normalize compatibility aliases during load instead of spreading legacy handling across call sites. `src/psc/config.py` maps flat keys like `max_output_tokens` and `reasoning_effort` into nested config objects before instantiating `ModelConfig`.
- Resolve project-relative paths through config methods instead of manual string joins. Use `resolve_data_dir()` and `resolve_output_dir()` from `src/psc/config.py`, and `resolve_output_dir()` from `src/psc/swebench/config.py`.

**Config files:**
- Keep YAML keys aligned with dataclass field names. The current configs in `configs/default.yaml`, `configs/experiment_openai.yaml`, and `configs/swe_bench_small.yaml` mirror the dataclass tree closely.
- Put provider constraints in comments inside YAML when the limitation is operational rather than structural. `configs/default.yaml` and `configs/experiment_openai.yaml` document unsupported `temperature` and `24h` cache retention for `gpt-5-mini`.

## Code Style

**Formatting:**
- No formatter configuration is detected in the repo root. `pyproject.toml` contains package metadata and setuptools configuration only; there is no `[tool.black]`, `[tool.ruff]`, `[tool.pytest]`, `ruff.toml`, or `pytest.ini`.
- Match the existing handwritten style:
  - `from __future__ import annotations` at the top of nearly every module
  - standard-library imports first, then third-party imports, then `psc.*` imports
  - explicit type hints on public functions and many private helpers
  - blank lines between logical sections

**Linting:**
- No lint config is detected. There is no repo-owned `ruff`, `flake8`, `pylint`, or `mypy` configuration file at the root.
- Follow the current code’s implicit standard instead: typed functions, small helpers, and explicit error messages.

## Import Organization

**Order:**
1. `__future__` import
2. Standard library imports
3. Third-party imports
4. Local package imports from `psc.*`

**Path Aliases:**
- No import alias system is configured.
- CLI scripts prepend `src/` to `sys.path` before importing the package. Follow the pattern used in `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/run_swe_bench_subset.py`, and `scripts/swe_bench_trace_collector.py`.

## Prompt And Trace Conventions

**Prompt assembly:**
- Build prompts from explicit sections rather than ad hoc string concatenation. `src/psc/prompt_layout.py` formats prompts into stable prefix, compacted state block, recent raw tail, and current user turn.
- Preserve the stable prompt markers exactly. `PromptSections.as_text()` in `src/psc/types.py` emits headers such as `### STABLE PREFIX ###` and `### CURRENT USER TURN ###`.

**Compaction state:**
- Keep compacted memory in structured buckets with stable headings. `src/psc/compact_schema.py` renders `Goal`, `Constraints`, `Verified Facts`, `Open TODOs`, `Failed Attempts / Forbidden Paths`, `Executable Details`, `Next Step`, and `Refs`.
- Treat trace content as the source of truth for evaluation and compaction. `src/psc/trace_loader.py` reads JSON traces into `Trace` and `Turn` dataclasses, while `src/psc/validator.py` scores outputs against `expected_constraints`, `expected_next_step`, and `success_keywords`.

## Error Handling

**Patterns:**
- Raise built-in exceptions with actionable context. Examples:
  - `ValueError` for invalid config or solver payloads in `src/psc/llm/client.py`, `src/psc/swebench/solver.py`, and `src/psc/swebench/workspace.py`
  - `KeyError` for unknown registry entries in `src/psc/experiments/runner.py` and `src/psc/adapters/importer.py`
  - `RuntimeError` for subprocess failures in `src/psc/swebench/evaluation.py`, `src/psc/swebench/workspace.py`, and `src/psc/collectors/swe_bench.py`
  - `FileExistsError` and `FileNotFoundError` for collector/workspace state conflicts in `src/psc/collectors/swe_bench.py` and `src/psc/swebench/workspace.py`
- Prefer explicit return-code inspection for subprocesses instead of `check=True`. `src/psc/swebench/evaluation.py`, `src/psc/swebench/workspace.py`, and `src/psc/collectors/swe_bench.py` all call `subprocess.run(..., check=False)` and convert failures into structured results or raised errors.
- Capture partial failures into output payloads when the run should continue. `run_official_harness()` in `src/psc/swebench/evaluation.py` stores JSON parse errors inside the returned summary instead of crashing after the harness completes.

## Logging

**Framework:** `logging` for library/runtime code, `print()` for CLI scripts

**Patterns:**
- Use `get_logger()` from `src/psc/utils/logging.py` for long-running library flows. Current logger consumers are `src/psc/experiments/runner.py` and `src/psc/swebench/solver.py`.
- Keep CLI user feedback simple and line-oriented with `print()`. This is the standard in `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/import_benchmark_traces.py`, `scripts/run_swe_bench_subset.py`, and `scripts/swe_bench_trace_collector.py`.
- Persist machine-readable outputs in JSON or JSONL instead of scraping console text. Use `write_json()`, `append_jsonl()`, and `write_text()` from `src/psc/utils/io.py`.

## Comments

**When to Comment:**
- Keep comments sparse and reserve them for non-obvious constraints or future work. Current examples:
  - provider limitations in `configs/default.yaml` and `configs/experiment_openai.yaml`
  - TODOs in `src/psc/llm/client.py` and `src/psc/metrics/cache_metrics.py`
- Do not add narration for straightforward assignments or control flow; most modules rely on clear naming instead.

**JSDoc/TSDoc:**
- Not applicable. This repo is Python-only.
- Python docstrings are minimal and usually appear on package surfaces or externally facing client classes, such as `src/psc/swebench/__init__.py`, `src/psc/collectors/__init__.py`, `src/psc/adapters/__init__.py`, and `src/psc/llm/client.py`.

## Function Design

**Size:** Small to medium helper functions are the norm. Heavy orchestration is concentrated in a few runner modules such as `src/psc/experiments/runner.py` and `src/psc/swebench/solver.py`.

**Parameters:**
- Prefer explicit parameters and keyword-only arguments when the call has multiple operational options. Examples: `build_prompt_sections()` in `src/psc/prompt_layout.py`, `run_official_harness()` in `src/psc/swebench/evaluation.py`, and `prepare_instance_workspace()` in `src/psc/swebench/workspace.py`.

**Return Values:**
- Return structured dataclasses or dictionaries for multi-field results. Examples: `MethodTurnOutput` from `src/psc/types.py`, `LocalEvaluationResult` from `src/psc/swebench/evaluation.py`, and bundle dictionaries returned by `ExperimentRunner.run()` in `src/psc/experiments/runner.py` and `SWEBenchSubsetRunner.run()` in `src/psc/swebench/solver.py`.
- Tuple returns are used when the caller immediately consumes multiple tightly related values. Examples: `PSCBaseMethod.prepare_turn()` in `src/psc/methods/psc_base.py` and `FreeFormCompactMethod.prepare_turn()` in `src/psc/baselines/free_form_compact.py`.

## Module Design

**Exports:**
- Expose small public package surfaces through `__init__.py` with explicit `__all__`. Examples: `src/psc/swebench/__init__.py`, `src/psc/collectors/__init__.py`, and `src/psc/adapters/__init__.py`.
- Keep registry-based extensibility local to the owning module. Examples: `METHOD_REGISTRY` in `src/psc/experiments/runner.py` and `ADAPTERS` in `src/psc/adapters/importer.py`.

**Barrel Files:**
- Barrel files are used sparingly and only for the top-level API of a subsystem. Do not add broad re-export layers unless the package already exposes one.

---

*Convention analysis: 2026-03-25*
