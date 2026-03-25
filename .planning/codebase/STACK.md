# Technology Stack

**Analysis Date:** 2026-03-25

## Languages

**Primary:**
- Python >=3.11 - application code lives in `src/psc`, and all runnable entrypoints are direct Python scripts under `scripts/`

**Secondary:**
- YAML - experiment and SWE-bench run configuration lives in `configs/default.yaml`, `configs/experiment_openai.yaml`, `configs/swe_bench_small.yaml`, and related files
- JSON / JSONL - raw datasets, adapted traces, collected runs, and result bundles live under `data/` and `outputs/`
- Shell / Git CLI - repository cloning, workspace setup, patch application, and evaluation are executed via subprocesses in `src/psc/swebench/workspace.py`, `src/psc/swebench/solver.py`, and `src/psc/swebench/evaluation.py`
- Markdown - operator documentation lives in `README.md`

## Runtime

**Environment:**
- CPython >=3.11 is required by `pyproject.toml`
- The bundled SWE-bench harness checkout in `third_party/SWE-bench/pyproject.toml` supports Python >=3.10, but the root project targets 3.11+
- Scripts expect a local source checkout and manually prepend `src/` to `sys.path` in `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/import_benchmark_traces.py`, `scripts/run_swe_bench_subset.py`, and related scripts

**Package Manager:**
- `pip` with `setuptools.build_meta` packaging from `pyproject.toml`
- Lockfile: missing

## Frameworks

**Core:**
- OpenAI Python SDK `openai>=1.0.0` - model calls use the Responses API in `src/psc/llm/client.py`
- Hugging Face `datasets>=2.19.0` - benchmark download paths use `load_dataset` in `scripts/download_swe_bench.py` and `scripts/download_weblinx.py`
- PyYAML `PyYAML>=6.0` - YAML config loading is centralized in `src/psc/config.py` and `src/psc/swebench/config.py`
- `python-dotenv>=1.0.0` - `.env` loading is done in `src/psc/llm/client.py`

**Testing:**
- No root test runner config is detected in the project root
- `pytest` is an operational dependency for SWE-bench local evaluation because `src/psc/swebench/evaluation.py` runs `python -m pytest` against selected tests inside prepared workspaces
- Official benchmark evaluation uses `python -m swebench.harness.run_evaluation` from the external `swebench` package in `src/psc/swebench/evaluation.py`

**Build/Dev:**
- `setuptools` package discovery uses `src` layout from `pyproject.toml`
- CLI orchestration is script-based rather than console-entry-point based; the primary entrypoints are `scripts/run_small_experiment.py`, `scripts/compare_methods.py`, `scripts/import_benchmark_traces.py`, `scripts/download_swe_bench.py`, `scripts/download_weblinx.py`, `scripts/download_agent_reward_bench.py`, `scripts/run_swe_bench_subset.py`, and `scripts/swe_bench_trace_collector.py`
- Git and Docker are required external CLIs for the SWE-bench workflow in `src/psc/swebench/workspace.py` and `src/psc/swebench/evaluation.py`

## Key Dependencies

**Critical:**
- `openai>=1.0.0` - required for `provider: openai` model execution in `src/psc/llm/client.py` and referenced by `configs/default.yaml`
- `datasets>=2.19.0` - required for downloading SWE-bench and WebLINX data in `scripts/download_swe_bench.py` and `scripts/download_weblinx.py`
- `PyYAML>=6.0` - required to parse every experiment config in `configs/*.yaml`
- `python-dotenv>=1.0.0` - required to load local API credentials from `.env` in `src/psc/llm/client.py`

**Infrastructure:**
- `requests` - used for direct Hugging Face JSON downloads in `scripts/download_agent_reward_bench.py`; not declared in the root `pyproject.toml`
- `huggingface_hub` - used for dataset file discovery in `scripts/download_agent_reward_bench.py`; not declared in the root `pyproject.toml`
- `pytest` - required by `src/psc/swebench/evaluation.py` for local selected-test execution; not declared in the root `pyproject.toml`
- `swebench` - required by `src/psc/swebench/evaluation.py` when `enable_official_harness: true`; the repo includes a vendored checkout at `third_party/SWE-bench`, but the root package manifest does not install it automatically
- Docker CLI - required by `src/psc/swebench/evaluation.py` for official harness runs
- Git CLI - required by `src/psc/swebench/workspace.py` and `src/psc/swebench/solver.py` for clone, fetch, checkout, diff, and patch application

## Configuration

**Environment:**
- Root configuration is file-driven through `configs/*.yaml`, parsed by `src/psc/config.py` and `src/psc/swebench/config.py`
- A local `.env` file is present at the repo root and is ignored by `.gitignore`; code only reads it through `load_dotenv()` in `src/psc/llm/client.py`
- Required secret: `OPENAI_API_KEY`
- Optional endpoint override: `OPENAI_BASE_URL`
- Model cache behavior is controlled by YAML fields mapped to `prompt_cache_key` and `prompt_cache_retention` in `src/psc/llm/client.py`

**Build:**
- Package metadata and interpreter floor: `pyproject.toml`
- Minimal install list: `requirements.txt`
- No root `Dockerfile`, `docker-compose`, `package.json`, or CI config for the main project is detected

## CLI / Scripts

**Primary commands:**
- `python scripts/run_small_experiment.py --config configs/experiment_openai.yaml` - run the core compaction experiment loop defined in `src/psc/experiments/runner.py`
- `python scripts/compare_methods.py --config configs/experiment_openai.yaml [--rerun]` - render a comparison table from experiment output
- `python scripts/import_benchmark_traces.py --input ... --output-dir ...` - convert raw benchmark data into PSC-native trace JSON using `src/psc/adapters/importer.py`
- `python scripts/download_swe_bench.py --dataset-id SWE-bench/SWE-bench --split test` - export official SWE-bench rows to local JSONL
- `python scripts/download_weblinx.py --dataset-id McGill-NLP/WebLINX --split validation` - cache and group WebLINX rows by demo
- `python scripts/download_agent_reward_bench.py --max-files 3` - sample AgentRewardBench JSON payloads from Hugging Face
- `python scripts/run_swe_bench_subset.py --config configs/swe_bench_small.yaml` - execute the solver loop plus optional evaluation
- `python scripts/swe_bench_trace_collector.py <subcommand>` - capture real assistant/user/tool trajectories into `trace.json` and `events.jsonl`

## Dataset / Runtime Dependencies

**Working data layout:**
- Mock traces for local/offline runs live in `data/mock_traces`
- Example benchmark imports live in `data/benchmark_examples/raw` and `data/benchmark_examples/adapted`
- SWE-bench data is split into `data/benchmarks/swe_bench/raw`, `data/benchmarks/swe_bench/adapted`, `data/benchmarks/swe_bench/collected_runs`, `data/benchmarks/swe_bench/repo_cache`, and `data/benchmarks/swe_bench/workspaces`
- WebLINX data lives in `data/benchmarks/weblinx/raw` and `data/benchmarks/weblinx/adapted`
- AgentRewardBench data lives in `data/benchmarks/agent_reward_bench/raw` and `data/benchmarks/agent_reward_bench/adapted`
- Hugging Face dataset cache files are stored under `data/hf_cache`
- Experiment outputs are written under `outputs/` and `outputs/swe_bench/`
- The official harness path augments `PYTHONPATH` with `shims/resource.py` from `shims/resource.py`

## Platform Requirements

**Development:**
- Python 3.11+
- Git CLI on PATH
- Network access to OpenAI, Hugging Face, and GitHub for non-mock workflows
- Docker on PATH for `enable_official_harness: true` runs in `configs/swe_bench_small.yaml` or `configs/swe_bench_official_smoke.yaml`

**Production:**
- Not a deployed service
- Current runtime model is a local batch / research CLI that reads from `data/` and writes results to `outputs/`

---

*Stack analysis: 2026-03-25*
