# Technology Stack

**Project:** Prefix-Stable Compaction (PSC)
**Researched:** 2026-03-25
**Scope:** Brownfield stack recommendation for continuing the existing Python research prototype, not redesigning it

## Recommended Stack

### Core Framework
| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| CPython | **3.12 primary**, keep `>=3.11` support for now | Main runtime | Safe upgrade target for a research repo that needs current wheels on Windows and Linux without pushing into edge-case interpreter churn. |
| `uv` | **0.10+ / current stable** | Environment management, lockfile, command runner | Official docs now give PSC exactly what it lacks: a checked-in cross-platform lockfile, reproducible sync, and a fast `uv run` workflow without forcing a packaging rewrite. |
| `setuptools` + `pyproject.toml` | Keep current backend | Packaging | The repo already has a working `src/` layout and PEP 621 metadata. Migrating build backends adds no research value right now. |
| OpenAI Python SDK | Current official line, pinned via lockfile | Responses API client | Keep the official SDK and the existing thin client wrapper. This project studies cache-aware compaction, so direct API control matters more than adding an agent framework. |
| Hugging Face `datasets` | Current 4.x line | Benchmark ingest and replay data loading | Still the right choice for loading Hub datasets, local files, offline cache, split slicing, and revision-pinned dataset access. |

### Experiment Storage
| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Local filesystem | n/a | Source-of-truth artifact store | This is a batch research harness, not a service. File-first artifacts are easier to diff, inspect, archive, and cite in papers. |
| JSON / JSONL | Keep | Raw traces, events, prediction bundles | Preserve the current immutable raw-data posture. JSONL remains the best format for append-only run logs and replay traces. |
| Parquet via `pyarrow` | Current 23.x line | Normalized run tables and ablation summaries | Add this now. It is the missing middle layer between raw trace JSON and paper-ready comparison tables. |
| `pandas` | Current stable line | Result aggregation and reporting | Use for joinable experiment tables, ablation summaries, and export to Markdown/CSV. Do not use it as the raw data store. |

### Infrastructure
| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Docker | Current stable | Official SWE-bench harness execution | SWE-bench’s official harness is Docker-based for reproducible evaluation. Keep Docker as the source of truth for benchmark scoring. |
| Linux Docker host for official evals | Current stable | Reproducible benchmark execution | Windows can stay the operator environment, but official solver-in-the-loop benchmark numbers should be treated as Linux/Docker outputs. |
| Git CLI | Current stable | Workspace cloning, patching, diffing | Already integral to the solver path and still the correct primitive for SWE-bench-style repo tasks. |

### Supporting Libraries
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `PyYAML` | 6.x | Experiment config loading | Keep. The current YAML config surface is small and understandable. |
| `python-dotenv` | 1.x | Local secret loading | Keep for local research ergonomics. |
| `requests` | Current stable | Direct file fetches used by import/download scripts | Add explicitly to the project manifest; it is already used indirectly in the brownfield codebase. |
| `huggingface_hub` | Current stable | Hub file listing and direct dataset file access | Add explicitly to the project manifest; current scripts already depend on it. |
| `pytest` | Current stable | Unit and integration tests | Add as a first-class dev dependency. Use it for adapters, metrics, config parsing, prompt layout, and client usage parsing. |
| `pytest-xdist` | Current stable | Faster CPU-bound local test runs | Use for local unit/integration tests only. Do **not** use it for cache-sensitive API measurement runs. |
| `ruff` | Current stable | Lint + format | One fast tool is enough here. It replaces the usual multi-tool lint/format stack without ceremony. |
| `mypy` | 1.19.x line | Gradual static typing | Good fit for an existing typed dataclass-heavy codebase. Start with `src/psc` and grow coverage incrementally. |

## Tooling Posture

### Keep
- Keep the repo as a **Python-first CLI research harness** with `src/psc`, script entrypoints, YAML configs, and local artifact outputs.
- Keep the **thin provider abstraction** around the OpenAI SDK. PSC needs explicit control over prompt shape, cache keys, and usage accounting.
- Keep **benchmark adapters and replay traces** as local data assets, not hidden behind a database or experiment platform.
- Keep **server-side compaction** out of the main method under study. OpenAI now exposes a compaction endpoint, but it is not the research contribution here.

### Tighten
- Make `pyproject.toml` + `uv.lock` the source of truth. Keep `requirements.txt` only as an export target for compatibility if needed.
- Add **dependency groups**: runtime, `dev`, and `swebench`.
  - `runtime`: `openai`, `datasets`, `PyYAML`, `python-dotenv`, `requests`, `huggingface_hub`, `pandas`, `pyarrow`
  - `dev`: `pytest`, `pytest-xdist`, `ruff`, `mypy`
  - `swebench`: `swebench`, plus any harness-only helpers
- Add root tool config in `pyproject.toml` for `ruff`, `mypy`, and `pytest` so every run uses the same settings.
- Split artifacts into two layers:
  - Raw immutable artifacts: traces, events, raw responses, predictions, harness reports
  - Derived analysis artifacts: Parquet tables and Markdown/CSV summaries
- Pin **model snapshots**, not aliases, for any experiment that will be compared over time.
- Move model-specific capability assumptions out of hardcoded one-off checks and into config or a capability map. The current code is too tied to `gpt-5-mini` quirks.

### Model/API Posture
- Keep the **Responses API** as the primary inference interface.
- For **continuity with existing PSC runs**, use a snapshot-pinned small model lane such as `gpt-5-mini-2025-08-07`.
- For **solver-quality spot checks**, add a separate higher-quality lane such as `gpt-5.4-2026-03-05`; do not mix these numbers into the same headline table as the cheap replay lane.
- Keep `prompt_cache_key` explicit and stable. Prompt caching only helps on exact prefix matches, and OpenAI recommends static content first, dynamic content last.
- Keep request concurrency conservative for cache studies. OpenAI’s prompt-caching guide notes that once the same prefix and cache key exceed roughly 15 requests/minute, overflow can reduce cache effectiveness.
- Default to `prompt_cache_retention: in_memory`. Use `24h` only in experiments explicitly studying retention on models that support it.

### Evaluation Posture
- Treat **AgentRewardBench and WebLINX replay** as the primary PSC evaluation lane.
- Treat **SWE-bench official harness results** as a secondary lane gated by solver quality and Docker execution, not as the first-line compaction signal.
- Keep **local pytest-based SWE-bench checks** as a smoke test only. They are useful for debugging, not for headline benchmark claims.

## Do Not Add Yet

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Env / packaging | `uv` + existing `setuptools` | Poetry / Hatch migration | Brownfield churn with little research payoff. |
| Agent stack | Thin in-repo client + scripts | LangChain / LlamaIndex / full agent framework | This project studies compaction and replay, not framework orchestration. |
| Config system | YAML + dataclasses | Hydra / Pydantic settings overhaul | Current config surface is still small; a migration would mostly create ceremony. |
| Experiment tracking | File-first artifacts | MLflow / Weights & Biases / databases | Overkill until the experiment matrix and collaboration needs are materially larger. |
| Runtime architecture | Mostly synchronous, low-concurrency batch runner | Async high-throughput worker system | Higher throughput can distort prompt-cache measurements and adds failure modes. |
| Data platform | JSONL + Parquet on disk | Postgres / DuckDB service layer | Not needed yet; add only if multi-user querying becomes a bottleneck. |

## Installation

```bash
# Primary workflow
uv sync --group dev --group swebench

# If exporting for compatibility with older scripts or CI jobs
uv export --format requirements.txt --output-file requirements.txt

# Core verification commands
uv run ruff check .
uv run ruff format --check .
uv run mypy src/psc scripts
uv run pytest -q
```

Recommended dependency shape after tightening manifests:

```bash
# Runtime additions missing from the current brownfield manifest
uv add requests huggingface_hub pandas pyarrow

# Dev tooling
uv add --group dev pytest pytest-xdist ruff mypy

# Harness-only dependency
uv add --group swebench swebench
```

## Sources

- uv project layout and lockfiles: https://docs.astral.sh/uv/concepts/projects/layout/
- uv locking and syncing: https://docs.astral.sh/uv/concepts/projects/sync/
- Ruff overview: https://docs.astral.sh/ruff/
- Ruff formatter: https://docs.astral.sh/ruff/formatter/
- pytest good integration practices: https://docs.pytest.org/en/latest/goodpractices.html
- mypy for existing codebases: https://mypy.readthedocs.io/en/stable/existing_code.html
- Hugging Face Datasets loading and revision/local/parquet support: https://huggingface.co/docs/datasets/loading
- Hugging Face Datasets PyPI current release line: https://pypi.org/project/datasets/
- OpenAI models overview: https://developers.openai.com/api/docs/models
- OpenAI GPT-5 mini model page: https://developers.openai.com/api/docs/models/gpt-5-mini
- OpenAI GPT-5.4 model page: https://developers.openai.com/api/docs/models/gpt-5.4
- OpenAI prompt caching guide: https://platform.openai.com/docs/guides/prompt-caching/prompt-caching
- SWE-bench Docker setup: https://www.swebench.com/SWE-bench/guides/docker_setup/
- SWE-bench harness reference: https://www.swebench.com/SWE-bench/reference/harness/
- pandas API reference: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_parquet.html
- pyarrow PyPI current release line: https://pypi.org/project/pyarrow/
