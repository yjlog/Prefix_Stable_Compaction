# Prefix-Stable Compaction (PSC)

Minimal research scaffold for:

`Prefix-Stable Compaction (PSC): Cache-Preserving Context Compression for Long-Horizon LLM Agents`

This repository is intentionally small. It focuses on compaction only, with lightweight baselines, a structured PSC skeleton, mock traces, and an OpenAI Responses API based experiment loop.

## Scope

- Compaction only
- No full agent framework redesign
- No RL or training-heavy pipeline
- API-friendly architecture with a swappable LLM client
- Minimal viable experiments first

## Project Layout

```text
.
|-- README.md
|-- requirements.txt
|-- pyproject.toml
|-- configs/
|   |-- default.yaml
|   |-- experiment_mock.yaml
|   |-- experiment_openai.yaml
|   `-- experiment_small.yaml
|-- data/
|   |-- benchmark_examples/
|   |   |-- raw/
|   |   `-- adapted/
|   `-- mock_traces/
|       |-- coding_refactor.json
|       |-- debug_config.json
|       `-- search_summary.json
|-- scripts/
|   |-- import_benchmark_traces.py
|   |-- run_small_experiment.py
|   `-- compare_methods.py
`-- src/
    `-- psc/
        |-- adapters/
        |-- __init__.py
        |-- compact_schema.py
        |-- config.py
        |-- context_classifier.py
        |-- merger.py
        |-- patch_ops.py
        |-- prompt_layout.py
        |-- trace_loader.py
        |-- types.py
        |-- validator.py
        |-- baselines/
        |   |-- __init__.py
        |   |-- free_form_compact.py
        |   `-- no_compact.py
        |-- experiments/
        |   |-- __init__.py
        |   |-- compare.py
        |   |-- evaluator.py
        |   `-- runner.py
        |-- llm/
        |   |-- __init__.py
        |   |-- client.py
        |   `-- prompts.py
        |-- methods/
        |   |-- __init__.py
        |   |-- psc_base.py
        |   `-- psc_cache.py
        |-- metrics/
        |   |-- __init__.py
        |   |-- cache_metrics.py
        |   |-- token_metrics.py
        |   `-- trace_metrics.py
        `-- utils/
            |-- __init__.py
            |-- io.py
            |-- logging.py
            `-- text_diff.py
```

## What Is Implemented

- `no_compact`: retains history in the raw tail
- `free_form_compact`: rewrites a summary block using the configured backend summarizer
- `psc_base`: classifies context and updates a structured compact state via patches
- `psc_cache`: same structured state, but evaluated with segmented cache approximation
- Prompt layout with:
  - Stable Prefix
  - Compacted State Block
  - Recent Raw Tail
  - Current User Turn
- Metrics hooks for:
  - prompt tokens
  - cached tokens
  - cache hit ratio
  - latency
  - prefix stability / drift
  - post-compact cache recovery
  - constraint recall
  - action consistency

## API Setup

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Create a local `.env` from `.env.example` and fill in your API key:

```bash
OPENAI_API_KEY=your_api_key_here
```

3. Choose your model in `configs/experiment_openai.yaml`:

```yaml
model:
  provider: openai
  model_name: gpt-5-mini
  generation:
    max_output_tokens: 400
    temperature:
  reasoning:
    effort: minimal
  cache:
    key_prefix: psc-openai
    retention: in_memory
```

For `gpt-5-mini`, keep `generation.temperature` empty and keep `cache.retention` as `in_memory`.

4. If you want to use a compatible endpoint instead of the default OpenAI API, also set:

```bash
OPENAI_BASE_URL=https://your-compatible-endpoint/v1
```

## Important Notes

- With `provider: openai`, completions and free-form summaries use the OpenAI Responses API.
- When the API returns usage details, the runner records real `input_tokens`, `cached_tokens`, and latency.
- The cache-isolation metric for `psc_cache` still contains an approximation layer for segmented reuse analysis.
- `configs/experiment_mock.yaml` remains available for offline debugging.
- `configs/experiment_openai.yaml` is the recommended config for real API experiments.

## Real Benchmark Import

The project now includes a benchmark trace adapter layer that converts raw benchmark trajectories into PSC-native trace JSON before running experiments.

Supported raw input styles:

- `generic_messages`: records with `messages`, `conversation`, `turns`, or `items`
- `agent_trajectory`: records with `steps`, `events`, or `trajectory`
- `swe_bench`: official SWE-bench records with `instance_id`, `repo`, `base_commit`, and `problem_statement`
- `auto`: detect the adapter from the raw record keys

Import raw benchmark data like this:

```bash
python scripts/import_benchmark_traces.py \
  --input data/benchmark_examples/raw \
  --output-dir data/benchmark_examples/adapted \
  --benchmark-name benchmark_examples
```

Then point an experiment config at the adapted directory:

```yaml
data_dir: data/benchmark_examples/adapted
```

The adapter preserves benchmark metadata in each imported trace and automatically moves `system` or `instruction` content into the PSC stable prefix.

## SWE-bench Workflow

The repository includes a dedicated SWE-bench adapter and a separate raw-data download script. The raw export and the adapted PSC traces are intentionally separated:

- `data/benchmarks/swe_bench/raw/...`: official dataset rows exported to JSONL without adding or removing row-level fields
- `data/benchmarks/swe_bench/adapted/...`: PSC-native traces derived from the raw files for compaction experiments

Download an official SWE-bench split from Hugging Face:

```bash
python scripts/download_swe_bench.py \
  --dataset-id SWE-bench/SWE-bench \
  --split test
```

For a smaller official subset, you can switch `--dataset-id` to `SWE-bench/SWE-bench_Lite` or `SWE-bench/SWE-bench_Verified`.

Import the downloaded raw file into PSC-native traces:

```bash
python scripts/import_benchmark_traces.py \
  --input data/benchmarks/swe_bench/raw/SWE-bench__SWE-bench/test.jsonl \
  --output-dir data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test \
  --adapter swe_bench \
  --benchmark-name swe_bench
```

The SWE-bench adapter:

- keeps repository / commit / instance metadata in `trace.metadata`
- uses the original `problem_statement` as the first user turn
- optionally adds `hints_text` as a second user turn
- does not inject the gold `patch` or `test_patch` into the prompt
- marks the imported trace as a benchmark seed task rather than an existing multi-turn agent trajectory

Important: the current in-repo validator is not an official SWE-bench scorer. Real SWE-bench success must eventually be measured by applying a generated patch inside the benchmark harness and running the benchmark tests.

## SWE-bench Agent-Run Collector

The repository also includes a dedicated collector for recording real SWE-bench solving runs into PSC-native traces. This is useful when you start with an adapted SWE-bench seed task and then want to capture the actual multi-turn assistant and tool trajectory that happened while working in a repository.

Each collected run is written as:

- `trace.json`: the current PSC-native trace snapshot
- `events.jsonl`: an append-only event log for auditing the run history

Initialize a run from an adapted SWE-bench seed trace:

```bash
python scripts/swe_bench_trace_collector.py init \
  --seed-trace data/benchmarks/swe_bench/adapted/SWE-bench__SWE-bench_test/astropy__astropy-11693.json \
  --workspace path/to/checked_out/repo
```

Append assistant text manually:

```bash
python scripts/swe_bench_trace_collector.py assistant \
  --run-dir data/benchmarks/swe_bench/collected_runs/astropy__astropy-11693__run__... \
  --content "I will inspect the WCS wrapper and the failing test locations first."
```

Record a shell command automatically as a `tool` turn:

```bash
python scripts/swe_bench_trace_collector.py shell \
  --run-dir data/benchmarks/swe_bench/collected_runs/astropy__astropy-11693__run__... \
  --shell-command "git status"
```

Finalize the run once the trajectory is complete:

```bash
python scripts/swe_bench_trace_collector.py finalize \
  --run-dir data/benchmarks/swe_bench/collected_runs/astropy__astropy-11693__run__... \
  --status completed
```

Important details:

- the collector keeps the original SWE-bench seed turns and appends real assistant / tool / follow-up user turns after them
- shell command outputs are truncated only in the rendered tool turn content to keep `trace.json` manageable; the full stdout/stderr is preserved in `events.jsonl`
- the collector records raw tool-triggered trajectories faithfully, even though the current experiment runner still assumes user-triggered checkpoints

## SWE-bench Minimal Solver Loop

The repository now includes a minimal SWE-bench solver loop that can:

- prepare per-instance repository workspaces from the adapted SWE-bench seed traces
- run a small subset with a selected compaction method (`no_compact`, `free_form_compact`, `psc_base`, or `psc_cache`)
- automatically record the real multi-turn assistant/tool trajectory with the collector
- generate a patch diff and run a minimal local pytest-based evaluation
- optionally invoke the official Docker-based SWE-bench harness if you install `swebench` and have Docker available

Run a small subset:

```bash
python scripts/run_swe_bench_subset.py --config configs/swe_bench_small.yaml
```

The current default config uses `psc_cache` and `gpt-5-mini`, and writes bundle outputs to `outputs/swe_bench/`.

Important notes:

- local evaluation is only a lightweight fallback that runs the `FAIL_TO_PASS` and `PASS_TO_PASS` tests with `pytest`
- official benchmark evaluation is available as an optional hook and requires the official `swebench.harness.run_evaluation` module plus Docker
- the new experiment config `configs/experiment_swe_bench_collected.yaml` points the compaction runner at `data/benchmarks/swe_bench/collected_runs`

## Quick Start

```bash
python -m pip install -r requirements.txt
python scripts/run_small_experiment.py --config configs/experiment_openai.yaml
python scripts/compare_methods.py --config configs/experiment_openai.yaml
python scripts/compare_methods.py --config configs/experiment_openai.yaml --rerun
```

The plain `compare_methods.py` command reads an existing results bundle if present. Use `--rerun` only when you intentionally want to spend API calls again.

Results are written to `outputs/`.

## Extending Later

- Improve heuristics in `src/psc/context_classifier.py`
- Add trace loaders for real tool-use logs
- Tighten prompt templates and schema-specific API instructions
- Compare real `cached_tokens` against the segmented PSC approximation
