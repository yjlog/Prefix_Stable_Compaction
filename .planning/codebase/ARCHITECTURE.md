# Architecture

**Analysis Date:** 2026-03-25

## Pattern Overview

**Overall:** Script-driven layered research pipeline.

**Key Characteristics:**
- CLI entrypoints in `scripts/` bootstrap `src/` onto `sys.path` and hand off into package code under `src/psc/`.
- Core PSC behavior is organized around trace-shaped dataclasses in `src/psc/types.py`, compaction method objects in `src/psc/baselines/` and `src/psc/methods/`, and orchestration layers in `src/psc/experiments/` and `src/psc/swebench/`.
- Benchmark support is split into two phases: raw-data import adapters in `src/psc/adapters/`, then runtime collection / evaluation for SWE-bench in `src/psc/collectors/` and `src/psc/swebench/`.

## Layers

**CLI / Script Layer:**
- Purpose: Parse arguments, resolve paths, and launch package workflows.
- Location: `scripts/`
- Contains: `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/import_benchmark_traces.py`, `scripts/run_swe_bench_subset.py`, `scripts/swe_bench_trace_collector.py`, dataset download helpers.
- Depends on: `src/psc/` modules plus standard-library argument parsing.
- Used by: Manual local runs; there are no installed console entry points in `pyproject.toml`.

**Configuration Layer:**
- Purpose: Convert YAML files into typed runtime settings.
- Location: `src/psc/config.py`, `src/psc/swebench/config.py`, `configs/*.yaml`
- Contains: `ExperimentConfig`, `ModelConfig`, `CompactionConfig`, `SWEBenchRunConfig`, workspace and evaluation settings.
- Depends on: `yaml`, dataclasses, path helpers.
- Used by: `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/run_swe_bench_subset.py`.

**Core Domain Model Layer:**
- Purpose: Define the trace, turn, compact-state, prompt-section, usage, and result shapes shared across the system.
- Location: `src/psc/types.py`
- Contains: `Trace`, `Turn`, `CompactState`, `PromptSections`, `TraceResult`, `TraceSummary`, `TurnResult`, `ValidationResult`.
- Depends on: Standard-library dataclasses and typing only.
- Used by: Every package layer.

**PSC State and Prompt Construction Layer:**
- Purpose: Build and mutate the compacted state that PSC methods feed into prompts.
- Location: `src/psc/compact_schema.py`, `src/psc/context_classifier.py`, `src/psc/patch_ops.py`, `src/psc/merger.py`, `src/psc/prompt_layout.py`
- Contains: Heuristic classification, patch inference, patch application, compact-state rendering, prompt section assembly.
- Depends on: `src/psc/types.py`, token helpers in `src/psc/metrics/token_metrics.py`.
- Used by: `src/psc/methods/psc_base.py`, `src/psc/methods/psc_cache.py`, indirectly by `src/psc/swebench/solver.py`.

**Compaction Method Layer:**
- Purpose: Encapsulate per-method prompt preparation and generation behavior.
- Location: `src/psc/baselines/`, `src/psc/methods/`
- Contains: `NoCompactMethod` in `src/psc/baselines/no_compact.py`, `FreeFormCompactMethod` in `src/psc/baselines/free_form_compact.py`, `PSCBaseMethod` in `src/psc/methods/psc_base.py`, `PSCCacheMethod` in `src/psc/methods/psc_cache.py`.
- Depends on: Core domain types, prompt layout, compact-state helpers, and the LLM client request model in `src/psc/llm/client.py`.
- Used by: `src/psc/experiments/runner.py` and `src/psc/swebench/solver.py` through `METHOD_REGISTRY`.

**LLM Gateway Layer:**
- Purpose: Hide model-provider details behind a shared `summarize` / `complete` surface.
- Location: `src/psc/llm/client.py`, `src/psc/llm/prompts.py`
- Contains: `MockLLMClient`, `OpenAICompatibleClient`, `CompletionRequest`, `CompletionResponse`, summary instruction text.
- Depends on: `openai`, `python-dotenv`, environment variables, PSC types.
- Used by: Experiment runner and SWE-bench subset runner.

**Experiment Orchestration Layer:**
- Purpose: Run compaction methods over traces, score each turn, and emit result bundles.
- Location: `src/psc/experiments/runner.py`, `src/psc/experiments/evaluator.py`, `src/psc/experiments/compare.py`, `src/psc/metrics/`
- Contains: `ExperimentRunner`, comparison rendering, validation delegation, token/cache/trace summary helpers.
- Depends on: Method layer, LLM gateway, trace loader, metrics, IO utilities.
- Used by: `scripts/run_small_experiment.py`, `scripts/compare_methods.py`.

**Benchmark Ingestion Layer:**
- Purpose: Convert raw benchmark records into PSC-native trace JSON.
- Location: `src/psc/adapters/`
- Contains: Shared adapter protocol in `src/psc/adapters/base.py`, common conversion helpers in `src/psc/adapters/common.py`, format-specific adapters for generic messages, agent trajectories, WebLINX, AgentRewardBench, and SWE-bench, plus `adapt_path()` in `src/psc/adapters/importer.py`.
- Depends on: PSC domain types and JSON IO helpers.
- Used by: `scripts/import_benchmark_traces.py`.

**Collected-Run and SWE-bench Runtime Layer:**
- Purpose: Prepare repository workspaces, record real tool trajectories, run a minimal solver loop, and evaluate patches.
- Location: `src/psc/collectors/swe_bench.py`, `src/psc/swebench/`
- Contains: `SWEBenchRunCollector`, `SWEBenchSubsetRunner`, workspace preparation, solver prompt construction, local pytest evaluation, optional official harness invocation.
- Depends on: Trace loader, method registry from `src/psc/experiments/runner.py`, LLM gateway, subprocess/git execution, filesystem IO.
- Used by: `scripts/run_swe_bench_subset.py`, `scripts/swe_bench_trace_collector.py`.

**Persistence and Utility Layer:**
- Purpose: Read and write JSON/text artifacts and configure basic logging.
- Location: `src/psc/utils/io.py`, `src/psc/utils/logging.py`, `src/psc/utils/text_diff.py`
- Contains: `read_json()`, `write_json()`, `append_jsonl()`, `ensure_dir()`, tokenization and prefix-diff helpers, logger creation.
- Depends on: Standard library only.
- Used by: All orchestration and adapter layers.

## Data Flow

**Experiment Flow:**

1. `scripts/run_small_experiment.py` loads a YAML config from `configs/*.yaml` through `src/psc/config.py`.
2. `src/psc/experiments/runner.py` loads traces from `config.data_dir` using `src/psc/trace_loader.py`.
3. For each configured method name, `METHOD_REGISTRY` in `src/psc/experiments/runner.py` constructs a method object from `src/psc/baselines/` or `src/psc/methods/`.
4. The runner iterates generation checkpoints from each `Trace`. Standard traces use user turns as generation triggers; collected traces use assistant turns plus the preceding non-assistant trigger turn.
5. Each method builds prompt sections through `src/psc/prompt_layout.py`. `PSCBaseMethod` and `PSCCacheMethod` may compact older turns by calling `infer_patches()` in `src/psc/patch_ops.py`, mutating `CompactState` through `apply_patches()` in `src/psc/merger.py`, and rendering the result with `render_compact_state()` in `src/psc/compact_schema.py`.
6. The selected client from `src/psc/llm/client.py` returns either mock output or an OpenAI Responses API completion.
7. `src/psc/experiments/runner.py` computes token and cache metrics via `src/psc/metrics/token_metrics.py` and `src/psc/metrics/cache_metrics.py`, validates each turn through `src/psc/validator.py`, and accumulates `TurnResult` / `TraceResult`.
8. Result artifacts are written to `config.output_dir` as per-trace JSON, optional prompt dumps, and a top-level `<experiment_name>_results.json` bundle.

**Benchmark Import Flow:**

1. Download scripts such as `scripts/download_swe_bench.py`, `scripts/download_agent_reward_bench.py`, and `scripts/download_weblinx.py` populate raw benchmark directories under `data/benchmarks/.../raw/`.
2. `scripts/import_benchmark_traces.py` resolves an input file or directory, optional stable-prefix text, and an adapter selection.
3. `adapt_path()` in `src/psc/adapters/importer.py` loads JSON or JSONL records and either auto-detects or explicitly selects an adapter.
4. Each adapter converts raw rows into a PSC-native `Trace` with `stable_prefix`, `turns`, and trace metadata. Examples: `src/psc/adapters/swe_bench.py` turns `problem_statement` and `hints_text` into user turns; `src/psc/adapters/weblinx.py` emits user, assistant, and tool turns from grouped browser steps.
5. Imported traces are written as one JSON file per trace under an adapted directory such as `data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test/`.

**Collected SWE-bench Experiment Flow:**

1. A config such as `configs/experiment_swe_bench_collected.yaml` points the standard experiment runner at `data/benchmarks/swe_bench/collected_runs/`.
2. `src/psc/trace_loader.py` discovers nested `trace.json` files, so collected runs become regular experiment inputs without a separate loader path.
3. `src/psc/experiments/runner.py` notices `trace.metadata.collector.collector_name` and switches checkpointing to replay the real assistant turns inside the collected run.

**SWE-bench Solver Flow:**

1. `scripts/run_swe_bench_subset.py` loads `SWEBenchRunConfig` from `src/psc/swebench/config.py`.
2. `src/psc/swebench/solver.py` selects seed traces from `workspace.seed_data_dir`, then prepares a repository clone for each instance with `prepare_instance_workspace()` in `src/psc/swebench/workspace.py`.
3. The solver initializes a collector run through `SWEBenchRunCollector.initialize_from_seed()` in `src/psc/collectors/swe_bench.py`, producing a run directory with `trace.json` and `events.jsonl`.
4. The solver reuses compaction methods from `METHOD_REGISTRY` in `src/psc/experiments/runner.py` to build the base PSC prompt, then appends a JSON-action instruction from `src/psc/swebench/prompts.py`.
5. The client returns a JSON action. `src/psc/swebench/solver.py` parses it into `SolverAction` and dispatches one of three paths: allowed read-only shell command, `git apply` patch, or finish.
6. Collector methods append assistant and tool turns back into the run trace so the evolving real trajectory remains PSC-native.
7. After the loop, `src/psc/swebench/evaluation.py` captures `git diff`, writes `predictions.jsonl`, optionally runs selected pytest cases from trace metadata, optionally invokes the official SWE-bench harness, and writes `evaluation_summary.json`.
8. `src/psc/swebench/solver.py` stores a run bundle under `outputs/swe_bench/`.

**State Management:**
- Method objects are stateful per trace. `FreeFormCompactMethod` stores `summary_text` in `src/psc/baselines/free_form_compact.py`; `PSCBaseMethod` stores `CompactState` and `compacted_until` in `src/psc/methods/psc_base.py`.
- Benchmark collectors persist mutable state to disk. `src/psc/collectors/swe_bench.py` updates `trace.json` and appends immutable event records to `events.jsonl` on every mutation.
- Most other layers are functional or short-lived orchestration wrappers over typed config objects and trace payloads.

## Key Abstractions

**Trace / Turn:**
- Purpose: Canonical conversation format used by both toy experiments and imported benchmarks.
- Examples: `src/psc/types.py`, `src/psc/trace_loader.py`, `src/psc/adapters/common.py`
- Pattern: Every workflow converges on a `Trace` with `stable_prefix`, ordered `turns`, optional validation hints, and free-form `metadata`.

**CompactState:**
- Purpose: Structured durable memory for PSC methods.
- Examples: `src/psc/types.py`, `src/psc/compact_schema.py`, `src/psc/methods/psc_base.py`
- Pattern: Older turns become `PatchOperation`s, which are merged into categorized state fields such as constraints, verified facts, TODOs, failed attempts, and next step.

**Method Object:**
- Purpose: Encapsulate one compaction strategy behind `reset()` and `run_turn()`.
- Examples: `src/psc/baselines/no_compact.py`, `src/psc/baselines/free_form_compact.py`, `src/psc/methods/psc_base.py`, `src/psc/methods/psc_cache.py`
- Pattern: Shared informal interface instead of an abstract base class; registration happens centrally in `src/psc/experiments/runner.py`.

**CompletionRequest / CompletionResponse:**
- Purpose: Provider-neutral request and response envelope for generation and summarization.
- Examples: `src/psc/llm/client.py`
- Pattern: All orchestration layers pass trace id, method name, goal, prompt, and optional compact state into the client rather than calling provider SDKs directly.

**Adapter:**
- Purpose: Normalize heterogeneous benchmark schemas into `Trace`.
- Examples: `src/psc/adapters/base.py`, `src/psc/adapters/importer.py`, `src/psc/adapters/swe_bench.py`
- Pattern: One adapter per raw schema, all wired into the `ADAPTERS` registry in `src/psc/adapters/importer.py`.

**Collector Run:**
- Purpose: Persist a live benchmark-solving trajectory as a PSC trace plus append-only audit log.
- Examples: `src/psc/collectors/swe_bench.py`, `scripts/swe_bench_trace_collector.py`
- Pattern: `trace.json` stays replayable by the experiment runner; `events.jsonl` preserves richer raw shell output and lifecycle events.

## Entry Points

**Standard Experiment Runner:**
- Location: `scripts/run_small_experiment.py`
- Triggers: Manual CLI runs against configs such as `configs/experiment_openai.yaml`, `configs/experiment_mock.yaml`, or `configs/experiment_swe_bench_collected.yaml`.
- Responsibilities: Load config, instantiate `ExperimentRunner`, run methods, print summary.

**Comparison Renderer:**
- Location: `scripts/compare_methods.py`
- Triggers: Manual CLI runs after or instead of rerunning an experiment.
- Responsibilities: Load an existing results bundle or rerun the experiment, then render a markdown table via `src/psc/experiments/compare.py`.

**Benchmark Importer:**
- Location: `scripts/import_benchmark_traces.py`
- Triggers: Manual conversion of raw benchmark exports into PSC-native traces.
- Responsibilities: Choose adapter, resolve stable prefix input, write imported traces.

**Collector CLI:**
- Location: `scripts/swe_bench_trace_collector.py`
- Triggers: Manual initialization or mutation of collected SWE-bench runs.
- Responsibilities: Create run directories, append user/assistant/tool turns, record shell commands, finalize run metadata.

**SWE-bench Subset Runner:**
- Location: `scripts/run_swe_bench_subset.py`
- Triggers: Manual solver-loop runs over adapted SWE-bench seed traces.
- Responsibilities: Prepare workspaces, invoke solver actions, record trajectories, evaluate outputs, emit run bundles.

## Error Handling

**Strategy:** Fail fast in library code, then persist structured status in benchmark artifacts where long-running workflows need post-mortem visibility.

**Patterns:**
- Misconfiguration and unsupported paths usually raise immediately. Examples: unknown method names in `src/psc/experiments/runner.py`, missing API keys or unsupported model settings in `src/psc/llm/client.py`, missing repo metadata in `src/psc/swebench/workspace.py`.
- Import auto-detection and adapter lookup in `src/psc/adapters/importer.py` raise `ValueError` or `KeyError` when a record schema is unknown.
- SWE-bench runtime code records operational failures into traces. Examples: shell commands are always appended as tool turns in `src/psc/collectors/swe_bench.py`; blocked or failed solver actions become collector artifacts in `src/psc/swebench/solver.py`.
- Evaluation prefers structured result payloads over exceptions for expected non-fatal cases. `run_local_selected_tests()` in `src/psc/swebench/evaluation.py` returns a skipped result when no test list is present.

## Cross-Cutting Concerns

**Logging:** `src/psc/utils/logging.py` provides a minimal stream logger. Only orchestration layers such as `src/psc/experiments/runner.py` and `src/psc/swebench/solver.py` use it.

**Validation:** Experiment-time validation is heuristic and local. `src/psc/validator.py` scores constraint recall, action consistency, and keyword hits from trace metadata; SWE-bench formal validation lives separately in `src/psc/swebench/evaluation.py`.

**Authentication:** `src/psc/llm/client.py` loads `.env` via `python-dotenv` and reads API credentials from environment variables configured in `ModelConfig`.

**Filesystem Boundaries:** Most workflows are file-based. Inputs come from `data/`, configs from `configs/`, and outputs are written to `outputs/` or collected-run directories under `data/benchmarks/swe_bench/collected_runs/`.

**External Runtime Coupling:** `src/psc/swebench/solver.py` reuses `METHOD_REGISTRY` from `src/psc/experiments/runner.py` instead of defining a separate method abstraction. Additions to compaction methods should preserve that shared registry contract.

---

*Architecture analysis: 2026-03-25*
