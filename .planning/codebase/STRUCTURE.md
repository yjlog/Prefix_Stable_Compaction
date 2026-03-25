# Codebase Structure

**Analysis Date:** 2026-03-25

## Directory Layout

```text
Prefix_stable_conpaction/
├── configs/                 # YAML configs for experiments, benchmark smoke runs, and SWE-bench solver runs
├── data/                    # Mock traces, raw benchmark exports, adapted traces, collected runs, repo caches, workspaces
├── outputs/                 # Generated result bundles, prompt dumps, summaries, and SWE-bench run outputs
├── scripts/                 # All CLI entrypoints; each script prepends `src/` to `sys.path`
├── shims/                   # Compatibility shims used when invoking the official SWE-bench harness
├── src/
│   └── psc/                 # Main Python package
├── third_party/             # External local checkouts such as `third_party/SWE-bench/`
├── .planning/codebase/      # Generated codebase-mapping documents
├── README.md                # User-facing workflow overview
├── pyproject.toml           # Package metadata for the `psc` package under `src/`
└── requirements.txt         # Minimal dependency list
```

## Directory Purposes

**`configs/`:**
- Purpose: Central place for runnable experiment and benchmark configurations.
- Contains: Standard experiment configs like `configs/experiment_openai.yaml`, benchmark-smoke configs like `configs/experiment_benchmark_smoke.yaml`, and SWE-bench solver configs like `configs/swe_bench_small.yaml` and `configs/swe_bench_official_smoke.yaml`.
- Key files: `configs/default.yaml`, `configs/experiment_swe_bench_collected.yaml`, `configs/swe_bench_small.yaml`

**`data/`:**
- Purpose: All non-code workflow inputs and intermediate benchmark assets.
- Contains: `data/mock_traces/` for local toy traces, `data/benchmark_examples/` for generic import examples, `data/benchmarks/agent_reward_bench/`, `data/benchmarks/weblinx/`, and `data/benchmarks/swe_bench/`.
- Key files: `data/mock_traces/coding_refactor.json`, `data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test/astropy__astropy-11693.json`, `data/benchmarks/swe_bench/collected_runs/astropy__astropy-11693__psc_cache/trace.json`

**`outputs/`:**
- Purpose: Result bundles and rendered experiment artifacts.
- Contains: Flat result JSON files in `outputs/`, organized historical artifacts in `outputs/prompts/`, `outputs/summaries/`, `outputs/traces/`, and solver bundles in `outputs/swe_bench/`.
- Key files: `outputs/experiment_swe_bench_collected_mock_results.json`, `outputs/swe_bench/swe_bench_official_smoke_20260318_v2_bundle.json`

**`scripts/`:**
- Purpose: Operational entrypoints for every workflow in the repository.
- Contains: Experiment runners, comparison rendering, benchmark downloads, benchmark import, collector CLI, and SWE-bench subset execution.
- Key files: `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/import_benchmark_traces.py`, `scripts/run_swe_bench_subset.py`, `scripts/swe_bench_trace_collector.py`

**`src/psc/`:**
- Purpose: Main package code.
- Contains: Core datamodels, prompt/compaction logic, LLM client, experiment orchestrators, adapters, collector runtime, metrics, and SWE-bench support.
- Key files: `src/psc/types.py`, `src/psc/experiments/runner.py`, `src/psc/adapters/importer.py`, `src/psc/swebench/solver.py`

**`src/psc/adapters/`:**
- Purpose: Format-to-trace conversion layer.
- Contains: `base.py`, `common.py`, registry wiring in `importer.py`, and one adapter module per raw schema.
- Key files: `src/psc/adapters/importer.py`, `src/psc/adapters/swe_bench.py`, `src/psc/adapters/weblinx.py`, `src/psc/adapters/agent_reward_bench.py`

**`src/psc/baselines/`:**
- Purpose: Simpler or non-structured compaction strategies.
- Contains: `no_compact.py` and `free_form_compact.py`.
- Key files: `src/psc/baselines/no_compact.py`, `src/psc/baselines/free_form_compact.py`

**`src/psc/methods/`:**
- Purpose: Structured PSC method implementations.
- Contains: `psc_base.py` and `psc_cache.py`.
- Key files: `src/psc/methods/psc_base.py`, `src/psc/methods/psc_cache.py`

**`src/psc/experiments/`:**
- Purpose: Standard trace replay, validation, and comparison logic.
- Contains: `runner.py`, `evaluator.py`, `compare.py`.
- Key files: `src/psc/experiments/runner.py`, `src/psc/experiments/compare.py`

**`src/psc/swebench/`:**
- Purpose: SWE-bench-specific runtime and evaluation stack.
- Contains: config parsing, workspace preparation, solver loop, solver prompt builder, evaluation helpers.
- Key files: `src/psc/swebench/config.py`, `src/psc/swebench/workspace.py`, `src/psc/swebench/solver.py`, `src/psc/swebench/evaluation.py`

**`src/psc/collectors/`:**
- Purpose: Persist real agent trajectories as replayable PSC traces.
- Contains: `swe_bench.py` and package export wiring.
- Key files: `src/psc/collectors/swe_bench.py`

**`src/psc/metrics/`:**
- Purpose: Metric calculations for prompt size, cache behavior, prefix drift, and result summarization.
- Contains: `token_metrics.py`, `cache_metrics.py`, `trace_metrics.py`.
- Key files: `src/psc/metrics/cache_metrics.py`, `src/psc/metrics/trace_metrics.py`

**`src/psc/utils/`:**
- Purpose: Shared low-level helpers.
- Contains: file IO, logging, and text-diff/tokenization helpers.
- Key files: `src/psc/utils/io.py`, `src/psc/utils/logging.py`, `src/psc/utils/text_diff.py`

**`shims/`:**
- Purpose: Compatibility support for harness execution on environments missing POSIX-only modules.
- Contains: `shims/resource.py`.
- Key files: `shims/resource.py`

**`third_party/`:**
- Purpose: Local external source trees.
- Contains: `third_party/SWE-bench/`.
- Key files: `third_party/SWE-bench/`

## Key File Locations

**Entry Points:**
- `scripts/run_small_experiment.py`: Standard experiment runner over `Trace` JSON inputs.
- `scripts/compare_methods.py`: Renders comparison tables from an existing or freshly rerun experiment bundle.
- `scripts/import_benchmark_traces.py`: Converts raw JSON/JSONL datasets into PSC-native traces.
- `scripts/download_swe_bench.py`: Exports an official SWE-bench split into local raw JSONL.
- `scripts/download_agent_reward_bench.py`: Downloads a small AgentRewardBench sample into local JSON.
- `scripts/download_weblinx.py`: Downloads and groups a WebLINX sample by demo.
- `scripts/swe_bench_trace_collector.py`: Manually manages collected SWE-bench runs.
- `scripts/run_swe_bench_subset.py`: Runs the minimal SWE-bench solver loop and evaluation flow.

**Configuration:**
- `src/psc/config.py`: Shared experiment config loader for standard experiments.
- `src/psc/swebench/config.py`: SWE-bench-specific config extension layer.
- `configs/default.yaml`: Base experiment shape and defaults.
- `configs/experiment_openai.yaml`: Standard OpenAI-backed experiment config.
- `configs/experiment_swe_bench_collected.yaml`: Replays collected SWE-bench runs through the normal experiment runner.
- `configs/swe_bench_small.yaml`: Minimal solver loop config with local pytest evaluation.

**Core Logic:**
- `src/psc/types.py`: Canonical runtime dataclasses.
- `src/psc/patch_ops.py`: Heuristic extraction of durable / episodic / volatile memory updates from turn text.
- `src/psc/compact_schema.py`: Compact-state rendering and token-budget trimming.
- `src/psc/llm/client.py`: Mock and OpenAI-compatible generation backend.
- `src/psc/experiments/runner.py`: Main method replay engine and output writer.
- `src/psc/adapters/importer.py`: Adapter registry and raw-record import loop.
- `src/psc/collectors/swe_bench.py`: Persistent collected-run store.
- `src/psc/swebench/solver.py`: Minimal benchmark-solving runtime.

**Testing:**
- `tests/`: Not detected.
- In-repo benchmark verification lives in `src/psc/swebench/evaluation.py` and uses target-repository pytest commands rather than repository-owned test suites.

## Script Entrypoints

**Standard Experiment Scripts:**
- `scripts/run_small_experiment.py` pairs with configs under `configs/experiment_*.yaml`.
- `scripts/compare_methods.py` expects the `<experiment_name>_results.json` written by `src/psc/experiments/runner.py`.

**Benchmark Preparation Scripts:**
- `scripts/download_swe_bench.py` writes raw files under `data/benchmarks/swe_bench/raw/`.
- `scripts/download_agent_reward_bench.py` writes raw samples under `data/benchmarks/agent_reward_bench/raw/`.
- `scripts/download_weblinx.py` writes grouped raw demos under `data/benchmarks/weblinx/raw/`.
- `scripts/import_benchmark_traces.py` writes adapted trace JSON into `data/benchmark_examples/adapted/` or `data/benchmarks/*/adapted/`.

**Benchmark Runtime Scripts:**
- `scripts/swe_bench_trace_collector.py` reads and writes collected runs under `data/benchmarks/swe_bench/collected_runs/`.
- `scripts/run_swe_bench_subset.py` coordinates `data/benchmarks/swe_bench/adapted/`, `data/benchmarks/swe_bench/repo_cache/`, `data/benchmarks/swe_bench/workspaces/`, collected runs, and `outputs/swe_bench/`.

## Naming Conventions

**Files:**
- Python modules use `snake_case.py`: `src/psc/trace_loader.py`, `src/psc/swebench/workspace.py`.
- Config files use descriptive snake_case YAML names keyed to the workflow: `configs/experiment_openai.yaml`, `configs/swe_bench_small.yaml`.
- Output bundles use `<experiment_or_run_name>_results.json`, `<experiment_or_run_name>_comparison.md`, or `<run_name>_bundle.json`.
- Trace files use trace ids as filenames: `data/mock_traces/coding_refactor.json`, `data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test/astropy__astropy-11693.json`.

**Directories:**
- Package directories use lower-case snake_case: `src/psc/swebench/`, `src/psc/adapters/`, `src/psc/collectors/`.
- Benchmark data directories are grouped by source and lifecycle stage: `raw/`, `adapted/`, `collected_runs/`, `repo_cache/`, `workspaces/`.

## Where to Add New Code

**New Standard Compaction Feature:**
- Primary code: `src/psc/methods/` for structured methods or `src/psc/baselines/` for simpler baselines.
- Registration: add the method to `METHOD_REGISTRY` in `src/psc/experiments/runner.py`.
- Config exposure: add the method name to a `methods:` list in `configs/*.yaml`.

**New Benchmark Adapter:**
- Implementation: add a module in `src/psc/adapters/`.
- Shared parsing helpers: use `src/psc/adapters/common.py` unless the schema genuinely needs a bespoke trace builder.
- Registration: wire it into the `ADAPTERS` map and optional auto-detection logic in `src/psc/adapters/importer.py`.
- CLI use: expose the adapter name in `scripts/import_benchmark_traces.py`.

**New Solver or Evaluation Behavior:**
- Solver-loop logic: `src/psc/swebench/solver.py`
- Workspace provisioning: `src/psc/swebench/workspace.py`
- Evaluation behavior: `src/psc/swebench/evaluation.py`
- Collector persistence: `src/psc/collectors/swe_bench.py`

**New CLI Command:**
- Implementation: add a script in `scripts/`.
- Import pattern: follow existing scripts by setting `PROJECT_ROOT`, prepending `src/` to `sys.path`, then importing from `psc`.

**Utilities:**
- Shared helpers: `src/psc/utils/`
- Shared datamodel additions: `src/psc/types.py`
- Shared config additions: `src/psc/config.py` or `src/psc/swebench/config.py`

## Special Directories

**`.planning/codebase/`:**
- Purpose: Stores architecture and mapping docs for other GSD commands.
- Generated: Yes
- Committed: Yes

**`.venv/`:**
- Purpose: Local Python environment.
- Generated: Yes
- Committed: No

**`outputs/`:**
- Purpose: Experiment and solver artifacts.
- Generated: Yes
- Committed: Mixed; the directory contains repository artifacts and also receives new runtime output.

**`data/benchmarks/swe_bench/repo_cache/`:**
- Purpose: Bare or full local clones used as reusable cache sources for benchmark workspaces.
- Generated: Yes
- Committed: No detected

**`data/benchmarks/swe_bench/workspaces/`:**
- Purpose: Per-run detached worktrees where solver actions execute.
- Generated: Yes
- Committed: No detected

**`data/benchmarks/swe_bench/collected_runs/`:**
- Purpose: Persistent replayable traces of real or simulated benchmark runs, each with `trace.json`, `events.jsonl`, and evaluation artifacts.
- Generated: Yes
- Committed: Mixed; collected run directories are present locally and may also be used as experiment inputs.

**`third_party/SWE-bench/`:**
- Purpose: Local checkout of the official SWE-bench project for harness access and reference.
- Generated: Yes
- Committed: No detected

---

*Structure analysis: 2026-03-25*
