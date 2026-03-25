# Testing Patterns

**Analysis Date:** 2026-03-25

## Test Framework

**Runner:**
- No repo-owned unit-test runner config is detected. There is no `tests/` package, no `*.test.py` or `*.spec.py` files in project-owned source paths, and no `pytest.ini` or `[tool.pytest]` section in `pyproject.toml`.
- `pytest` is still part of the validation story through subprocess execution in `src/psc/swebench/evaluation.py`, where `run_local_selected_tests()` invokes `python -m pytest` against benchmark-selected test IDs.

**Assertion Library:**
- Not applicable for in-repo tests because no project test suite is present.
- Validation relies on heuristic scoring in `src/psc/validator.py`, JSON summary inspection from `src/psc/experiments/runner.py`, and external benchmark test execution from `src/psc/swebench/evaluation.py`.

**Run Commands:**
```bash
python scripts/run_small_experiment.py --config configs/experiment_mock.yaml
python scripts/compare_methods.py --config configs/experiment_openai.yaml
python scripts/compare_methods.py --config configs/experiment_openai.yaml --rerun
python scripts/run_swe_bench_subset.py --config configs/swe_bench_small.yaml
python scripts/run_swe_bench_subset.py --config configs/swe_bench_official_smoke.yaml
python scripts/swe_bench_trace_collector.py init --seed-trace data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test/astropy__astropy-11693.json
```

## Test File Organization

**Location:**
- Formal tests are not co-located with source modules and are not stored in this repository.
- Verification inputs are data-driven:
  - `data/mock_traces/*.json` and `data/mock_traces/cache_sensitive/*.json` contain synthetic traces used by the experiment runner
  - `data/benchmarks/swe_bench/adapted/.../*.json` contains adapted SWE-bench traces with `fail_to_pass` and `pass_to_pass` metadata
  - `data/benchmarks/swe_bench/collected_runs/*/trace.json` stores collected multi-turn solver runs

**Naming:**
- Trace fixtures use descriptive scenario IDs such as `coding_refactor.json`, `debug_config.json`, and `search_cache_long.json` under `data/mock_traces/`.
- Result artifacts are named by method plus trace or run. Examples:
  - `outputs/summaries/experiment_small_results.json`
  - `outputs/traces/task_runs/psc_cache_search_summary.json`
  - `data/benchmarks/swe_bench/collected_runs/pallets__flask-4045__psc_cache__swe_bench_official_smoke_20260318_v2/evaluation_summary.json`

**Structure:**
```text
data/mock_traces/                            synthetic experiment fixtures
data/benchmarks/swe_bench/adapted/...        adapted benchmark seed traces
data/benchmarks/swe_bench/collected_runs/*/  collected solver trajectories + evaluation artifacts
outputs/summaries/                           experiment result bundles and comparison tables
outputs/traces/                              per-method per-trace run outputs
outputs/swe_bench/                           SWE-bench bundle summaries
```

## Test Strategy

**Current approach:**
- Use fixture-driven experiments rather than unit-level assertions. `src/psc/experiments/runner.py` loads traces, runs each compaction method, scores each checkpoint, and writes JSON summaries.
- Treat validation as comparative evaluation across methods. `src/psc/experiments/compare.py` aggregates per-trace metrics into method-level tables, and `scripts/compare_methods.py` prints and writes the markdown table.
- Use SWE-bench traces for task-level validation. `src/psc/swebench/solver.py` creates real workspaces, records tool trajectories, generates a patch, and triggers local or official evaluation hooks.

**What counts as success:**
- For regular PSC experiments, success is the final checkpoint’s `task_success` from `src/psc/validator.py`, derived from constraint recall plus action consistency or success-keyword overlap.
- For SWE-bench local fallback, success is `pytest` exit code `0` from `run_local_selected_tests()` in `src/psc/swebench/evaluation.py`.
- For official SWE-bench harness runs, success is the harness-reported `resolved` flag when present in `run_official_harness()` in `src/psc/swebench/evaluation.py`.

## Test Structure

**Suite Organization:**
```python
config = load_config(PROJECT_ROOT / args.config)
runner = ExperimentRunner(config, PROJECT_ROOT)
bundle = runner.run()
table = render_comparison_table(bundle["comparison"])
```

**Patterns:**
- Setup is config-driven. Scripts such as `scripts/run_small_experiment.py` and `scripts/run_swe_bench_subset.py` load YAML config first, then instantiate the runner.
- Execution is data-first. `src/psc/trace_loader.py` reads either flat `*.json` traces or nested `trace.json` files and turns them into `Trace` dataclasses.
- Assertions are replaced by metrics and persisted summaries. `src/psc/experiments/runner.py` writes per-trace outputs, a result bundle, and optional prompt dumps instead of raising on low-quality outputs.

## Mocking

**Framework:** In-process fake client rather than a mocking library

**Patterns:**
```python
def build_client(settings: ModelConfig) -> MockLLMClient | OpenAICompatibleClient:
    if settings.provider == "mock":
        return MockLLMClient()
    if settings.provider == "openai":
        return OpenAICompatibleClient(settings)
```

**What to Mock:**
- Use `provider: mock` configs such as `configs/experiment_mock.yaml` and `configs/experiment_swe_bench_collected_mock.yaml` when you need deterministic, offline validation.
- Keep algorithmic validation in the real pipeline. Even mock runs still go through `ExperimentRunner`, `validate_turn()`, metrics computation, JSON writing, and comparison rendering.

**What NOT to Mock:**
- Do not bypass `src/psc/trace_loader.py`, `src/psc/validator.py`, or `src/psc/metrics/*.py` if the goal is to compare compaction methods.
- Do not skip the collector/evaluation layer for SWE-bench workflow checks; `trace.json`, `events.jsonl`, `predictions.jsonl`, and `evaluation_summary.json` under `data/benchmarks/swe_bench/collected_runs/` are part of the verification contract.

## Fixtures and Factories

**Test Data:**
```json
{
  "trace_id": "coding_refactor",
  "expected_constraints": [
    "keep function parse_record(record: str) unchanged",
    "keep CLI output format unchanged"
  ],
  "expected_next_step": "normalize blank fields in parser.py before validate_fields"
}
```

**Location:**
- Synthetic fixtures live in `data/mock_traces/` and `data/mock_traces/cache_sensitive/`.
- Benchmark-derived fixtures live in `data/benchmarks/swe_bench/adapted/`.
- Collected real-run fixtures live in `data/benchmarks/swe_bench/collected_runs/`.

## Coverage

**Requirements:** None enforced

**View Coverage:**
```bash
Not detected
```

## Experiment Verification

**Regular PSC experiment flow:**
1. Pick a config from `configs/experiment_mock.yaml`, `configs/experiment_small.yaml`, `configs/experiment_openai.yaml`, `configs/experiment_cache_sensitive.yaml`, or `configs/experiment_swe_bench_collected.yaml`.
2. Run `scripts/run_small_experiment.py` to produce per-trace JSON outputs and an experiment bundle.
3. Run `scripts/compare_methods.py` to render the method comparison table and write `<experiment_name>_comparison.md`.
4. Inspect outputs under `outputs/`:
   - `outputs/summaries/*.json`
   - `outputs/summaries/*.md`
   - `outputs/traces/.../*.json`
   - optional prompt dumps when `logging.write_prompts: true`

**SWE-bench verification flow:**
1. Start from adapted traces in `data/benchmarks/swe_bench/adapted/...`.
2. Run `scripts/run_swe_bench_subset.py` with `configs/swe_bench_small.yaml` or `configs/swe_bench_official_smoke.yaml`.
3. Let `src/psc/swebench/workspace.py` clone/fetch the target repo and prepare a detached workspace at the benchmark commit.
4. Let `src/psc/swebench/solver.py` collect trajectory data into `data/benchmarks/swe_bench/collected_runs/*/trace.json` and `events.jsonl`.
5. Read `evaluation_summary.json` for local `pytest` or official harness results.

## Harness Usage

**Local fallback harness:**
- `run_local_selected_tests()` in `src/psc/swebench/evaluation.py` reads `fail_to_pass` and `pass_to_pass` from trace metadata and executes only those tests with `python -m pytest`.
- This is lightweight validation, not a full repo test suite. `README.md` explicitly states that local evaluation is only a fallback.

**Official SWE-bench harness:**
- `run_official_harness()` in `src/psc/swebench/evaluation.py` shells out to `python -m swebench.harness.run_evaluation`.
- Availability is gated by `can_run_official_harness()`, which requires both the `swebench` Python package and Docker.
- `configs/swe_bench_official_smoke.yaml` is the in-repo example for official-harness execution.
- Existing official-harness artifacts are already present, including `outputs/swe_bench/swe_bench_official_smoke_20260318_v2_bundle.json` and multiple `evaluation_summary.json` files under `data/benchmarks/swe_bench/collected_runs/`.

## Test Types

**Unit Tests:**
- Not used in the current repository state.

**Integration Tests:**
- The main verification mode is integration-style:
  - end-to-end experiment runs in `src/psc/experiments/runner.py`
  - adapter import flows in `scripts/import_benchmark_traces.py` plus `src/psc/adapters/importer.py`
  - SWE-bench workspace + solver + evaluation loops in `src/psc/swebench/solver.py`

**E2E Tests:**
- Optional benchmark E2E exists through the official SWE-bench harness path in `src/psc/swebench/evaluation.py`.

## Common Patterns

**Async Testing:**
```python
Not used
```

**Error Testing:**
```python
if not api_key:
    raise ValueError(
        f"Missing API key. Set {settings.api_key_env} in the environment or in a local .env file."
    )
```
- Error conditions are usually validated by direct exception raising or by persisted failure payloads, not by dedicated test cases.

## Current Gaps

**Missing automated unit coverage:**
- There are no direct tests for `src/psc/validator.py`, `src/psc/compact_schema.py`, `src/psc/metrics/cache_metrics.py`, or `src/psc/adapters/importer.py`.

**No enforced regression gate in CI:**
- No CI workflow or coverage threshold is detected in the repository root. Validation currently depends on a human running scripts and checking generated artifacts.

**Heuristic validation for core experiments:**
- `src/psc/validator.py` scores task success using keyword overlap and constraint recall. This is useful for fast experiments but weaker than executable behavioral checks.

**Dependency gap for local fallback tests:**
- `src/psc/swebench/evaluation.py` invokes `pytest`, but `requirements.txt` does not declare `pytest`. Local fallback depends on environment state instead of a pinned project dependency set.

**Official-harness runs can succeed without solving the task:**
- Existing summaries such as `data/benchmarks/swe_bench/collected_runs/pallets__flask-4045__psc_cache__swe_bench_official_smoke_20260318_v2/evaluation_summary.json` show a successful harness command with `task_success: false`, so consumers need to inspect semantic results instead of command exit code alone.

---

*Testing analysis: 2026-03-25*
