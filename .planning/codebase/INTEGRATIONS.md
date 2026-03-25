# External Integrations

**Analysis Date:** 2026-03-25

## APIs & External Services

**Model API:**
- OpenAI Responses API - used for compaction summaries and turn completions in `src/psc/llm/client.py`
  - SDK/Client: `openai`
  - Auth: `OPENAI_API_KEY`
  - Endpoint override: `OPENAI_BASE_URL`

**Benchmark Datasets:**
- Hugging Face Datasets - used to fetch official SWE-bench splits in `scripts/download_swe_bench.py`
  - SDK/Client: `datasets`
  - Auth: Not configured in code; current scripts assume public dataset access
- Hugging Face Datasets - used to fetch and cache WebLINX rows in `scripts/download_weblinx.py`
  - SDK/Client: `datasets`
  - Auth: Not configured in code; current scripts assume public dataset access
- Hugging Face Hub dataset files - used to enumerate and download AgentRewardBench JSON trajectories in `scripts/download_agent_reward_bench.py`
  - SDK/Client: `huggingface_hub`, `requests`
  - Auth: Not configured in code; current scripts assume public dataset access

**Source Repository Access:**
- GitHub repository cloning - used to materialize SWE-bench workspaces from `trace.metadata["repo"]` in `src/psc/swebench/workspace.py`
  - SDK/Client: Git CLI via `subprocess`
  - Auth: Not configured in code; current workflow assumes public GitHub repos

## Data Storage

**Databases:**
- None detected

**File Storage:**
- Local filesystem only
  - Raw benchmark exports: `data/benchmarks/swe_bench/raw`, `data/benchmarks/weblinx/raw`, `data/benchmarks/agent_reward_bench/raw`
  - Adapted PSC traces: `data/benchmark_examples/adapted`, `data/benchmarks/swe_bench/adapted`, `data/benchmarks/weblinx/adapted`, `data/benchmarks/agent_reward_bench/adapted`
  - Collected agent runs: `data/benchmarks/swe_bench/collected_runs/*/trace.json` and `data/benchmarks/swe_bench/collected_runs/*/events.jsonl`
  - Cached cloned repos: `data/benchmarks/swe_bench/repo_cache`
  - Ephemeral solver workspaces: `data/benchmarks/swe_bench/workspaces`
  - Experiment output bundles: `outputs/` and `outputs/swe_bench/`

**Caching:**
- OpenAI prompt caching is configured through `model.cache.key_prefix` and `model.cache.retention` in `configs/*.yaml`, then applied in `src/psc/llm/client.py`
- Hugging Face dataset cache directory is configurable through `--cache-dir` and defaults to `data/hf_cache` in `scripts/download_weblinx.py`
- Git repository reuse is implemented by cloning/fetching into `data/benchmarks/swe_bench/repo_cache` in `src/psc/swebench/workspace.py`

## Authentication & Identity

**Auth Provider:**
- OpenAI API key from environment or root `.env`
  - Implementation: `src/psc/llm/client.py` calls `load_dotenv()` and reads `OPENAI_API_KEY`
- No application-level user identity or session auth is implemented anywhere in `src/psc`

## Monitoring & Observability

**Error Tracking:**
- None detected

**Logs:**
- Standard library logging is used through `src/psc/utils/logging.py`
- Prompt dumps and JSON result bundles are written by `src/psc/experiments/runner.py`
- SWE-bench evaluation summaries are written by `src/psc/swebench/evaluation.py`
- Collector event streams are appended to `events.jsonl` by `src/psc/collectors/swe_bench.py`

## CI/CD & Deployment

**Hosting:**
- Not applicable; the repository is operated as a local CLI / research workflow

**CI Pipeline:**
- None detected for the root project
- `third_party/SWE-bench/.github/` belongs to the vendored SWE-bench checkout, not the root project runtime

## Environment Configuration

**Required env vars:**
- `OPENAI_API_KEY` for `provider: openai` runs from `src/psc/llm/client.py`
- `OPENAI_BASE_URL` is optional and only used when targeting an OpenAI-compatible endpoint from `src/psc/llm/client.py`
- Docker must be available on PATH for official harness execution in `src/psc/swebench/evaluation.py`
- `PYTHONPATH` is augmented at runtime with `shims/` by `_harness_env()` in `src/psc/swebench/evaluation.py`

**Secrets location:**
- Root `.env` file if present
- YAML config files such as `configs/experiment_openai.yaml` reference env var names, not secret values

## Webhooks & Callbacks

**Incoming:**
- None detected

**Outgoing:**
- HTTPS requests to OpenAI from `src/psc/llm/client.py`
- Hugging Face dataset downloads through `datasets.load_dataset` in `scripts/download_swe_bench.py` and `scripts/download_weblinx.py`
- Hugging Face HTTPS requests through `requests.get()` in `scripts/download_agent_reward_bench.py`
- Git clone / fetch traffic to GitHub in `src/psc/swebench/workspace.py`

## SWE-bench Harness

**Official harness path:**
- The official evaluator is invoked as `python -m swebench.harness.run_evaluation` in `src/psc/swebench/evaluation.py`
- Harness availability is gated by `can_run_official_harness()` in `src/psc/swebench/evaluation.py`, which requires both the `swebench` Python package and Docker on PATH
- Run configuration comes from `configs/swe_bench_small.yaml` and `configs/swe_bench_official_smoke.yaml`, parsed by `src/psc/swebench/config.py`
- Prediction handoff is file-based: `src/psc/swebench/solver.py` writes `predictions.jsonl`, then `src/psc/swebench/evaluation.py` reads harness reports from `logs/run_evaluation/.../report.json`
- The repository carries a vendored harness checkout in `third_party/SWE-bench`, but the runtime code still checks for an importable `swebench` package

**Local evaluation path:**
- Selected repository tests are executed with `python -m pytest` in `src/psc/swebench/evaluation.py`
- Test selectors come from imported SWE-bench metadata fields `FAIL_TO_PASS` and `PASS_TO_PASS`, parsed into trace metadata by `src/psc/adapters/swe_bench.py`

## Filesystem / Data Interfaces

**Trace import interface:**
- `scripts/import_benchmark_traces.py` accepts a file or directory of `.json` / `.jsonl` records and writes one PSC trace JSON per record
- Adapter dispatch is implemented in `src/psc/adapters/importer.py`
- Supported raw schemas are `generic_messages`, `agent_trajectory`, `swe_bench`, `agent_reward_bench`, and `weblinx`

**Collected run interface:**
- `scripts/swe_bench_trace_collector.py init` creates a run directory from an adapted seed trace
- `scripts/swe_bench_trace_collector.py assistant|user|tool|shell|finalize` appends turns or shell events into `trace.json` and `events.jsonl`
- `src/psc/collectors/swe_bench.py` preserves full shell stdout/stderr in the event log and stores truncated tool content in the trace snapshot

**Workspace interface:**
- `src/psc/swebench/workspace.py` clones a shared repo cache, creates a per-run workspace clone, and checks out the SWE-bench `base_commit`
- `src/psc/swebench/solver.py` only allows read-only shell prefixes from `src/psc/swebench/config.py` unless the action is `apply_patch`

---

*Integration audit: 2026-03-25*
