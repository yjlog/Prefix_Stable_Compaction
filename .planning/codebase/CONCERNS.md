# Codebase Concerns

**Analysis Date:** 2026-03-25

## Tech Debt

**Heuristic Compaction Pipeline:**
- Issue: durable / episodic / volatile classification and patch inference are driven by markers, cue phrases, and regexes rather than benchmark-calibrated extraction.
- Files: `src/psc/context_classifier.py`, `src/psc/patch_ops.py`, `src/psc/merger.py`, `src/psc/methods/psc_base.py`
- Impact: compaction quality depends on synthetic phrasing; real trajectories that do not contain the expected markers can lose goals, constraints, or executable details.
- Fix approach: add trace-level regression fixtures from `data/benchmarks/`, measure extraction accuracy explicitly, and move the classifier behind an interface that can be swapped for a schema-aware or learned extractor.

**Evaluation and Cache Metrics Are Simulated:**
- Issue: task success, cached-token counts, and latency are estimated heuristically for normal experiment runs.
- Files: `src/psc/validator.py`, `src/psc/metrics/cache_metrics.py`, `src/psc/experiments/runner.py`, `configs/experiment_mock.yaml`, `configs/experiment_openai.yaml`
- Impact: method comparisons can look stronger than they are; cache and latency numbers are not directly comparable to provider-reported behavior or official benchmark scoring.
- Fix approach: label simulated metrics separately in output bundles, gate external claims on provider usage fields from `src/psc/llm/client.py`, and keep harness-scored runs in a separate result class.

**Packaging and Bootstrap Are Incomplete:**
- Issue: operational dependencies and setup artifacts are missing from the root install path.
- Files: `pyproject.toml`, `requirements.txt`, `scripts/download_agent_reward_bench.py`, `src/psc/swebench/evaluation.py`, `README.md`
- Impact: fresh environments miss `requests`, `huggingface_hub`, `pytest`, and `swebench`; `README.md` instructs users to create `.env` from `.env.example`, but `.env.example` is not present.
- Fix approach: define `dev` and `benchmarks` extras in `pyproject.toml`, add `.env.example`, and document one supported bootstrap path for OpenAI-only runs vs SWE-bench runs.

## Known Bugs

**Mock Runs Can Leak the Gold Reference Response:**
- Symptoms: offline results can produce artificially good action text when the mock client falls back to the recorded assistant response.
- Files: `src/psc/llm/client.py`, `src/psc/experiments/runner.py`, `configs/experiment_mock.yaml`
- Trigger: any checkpoint where `reference_response` is populated and heuristic next-step inference fails.
- Workaround: treat mock runs as smoke tests only; do not use `configs/experiment_mock.yaml` for quality claims until the `reference_response` fallback is removed or renamed to explicit oracle mode.

**Official Harness Availability Depends on External Installation, Not the Vendored Checkout:**
- Symptoms: `enable_official_harness: true` can still skip official evaluation with "Python package 'swebench' is not installed."
- Files: `src/psc/swebench/evaluation.py`, `third_party/SWE-bench`, `configs/swe_bench_official_smoke.yaml`
- Trigger: running official-harness configs without separately installing the vendored `third_party/SWE-bench`.
- Workaround: install `third_party/SWE-bench` into the active environment before running official-harness configs.

**Local SWE-bench Test Results Can Be Environment-False:**
- Symptoms: selected tests fail or pass for environment reasons unrelated to the produced patch.
- Files: `src/psc/swebench/workspace.py`, `src/psc/swebench/evaluation.py`, `configs/swe_bench_small.yaml`
- Trigger: running `run_local_selected_tests()` in a plain checkout without benchmark-specific environment setup, dependency pinning, or containerization.
- Workaround: prefer `enable_official_harness: true` for benchmark reporting, or provision the exact repo environment manually before trusting local `pytest` results.

## Security Considerations

**Shell Guard Is Prefix-Based but Execution Uses a Real Shell:**
- Risk: `_is_shell_command_allowed()` only checks string prefixes, while `record_shell()` executes the entire string through `pwsh`, `powershell`, `bash`, or `sh`.
- Files: `src/psc/swebench/solver.py`, `src/psc/collectors/swe_bench.py`, `src/psc/swebench/config.py`
- Current mitigation: `configs/swe_bench_small.yaml` restricts the allowlist to read-oriented prefixes such as `git status`, `git diff`, `rg`, and `pytest`.
- Recommendations: reject shell metacharacters (`;`, `&&`, `||`, `|`, backticks, `$()`), split commands into argv form before execution, and store the allowlist as exact commands or structured command specs rather than prefix strings.

**Collector Logs Persist Raw Command Output:**
- Risk: `events.jsonl` records full `stdout` and `stderr`, including potentially sensitive repository content or secrets echoed by tools.
- Files: `src/psc/collectors/swe_bench.py`, `scripts/swe_bench_trace_collector.py`
- Current mitigation: the human-facing tool turn truncates displayed output before it is stored in `trace.json`.
- Recommendations: redact common secret patterns, cap stored bytes in `events.jsonl`, and add an opt-out for raw-output retention.

**Generated Artifacts Live Inside the Git Working Tree:**
- Risk: benchmark caches, workspaces, and run outputs are not ignored by the root `.gitignore`.
- Files: `.gitignore`, `outputs/`, `data/hf_cache/`, `data/benchmarks/swe_bench/workspaces/`, `data/benchmarks/swe_bench/repo_cache/`
- Current mitigation: `.gitignore` excludes only `.env`, `.venv/`, and `__pycache__/`.
- Recommendations: ignore generated data and run artifacts by default or move them under a dedicated untracked workspace root.

## Performance Bottlenecks

**Collector Persistence Does Full Trace Rewrites on Every Event:**
- Problem: each appended turn or shell event rewrites `trace.json` and then appends to `events.jsonl`.
- Files: `src/psc/collectors/swe_bench.py`
- Cause: `_persist_trace()` is called during append flows, and `_append_event()` writes the full trace again before appending the event record.
- Improvement path: batch trace snapshots, persist on checkpoints only, or keep `trace.json` append-only with periodic compaction.

**Import and Evaluation Paths Load Entire Datasets Into Memory:**
- Problem: raw JSON and JSONL inputs are materialized as Python lists before adaptation or comparison.
- Files: `src/psc/adapters/importer.py`, `scripts/download_swe_bench.py`, `src/psc/experiments/runner.py`
- Cause: `_load_records()` collects all records eagerly, and `ExperimentRunner.run()` keeps `all_results` in memory until the final bundle is written.
- Improvement path: stream records and results, write per-record manifests incrementally, and keep method-level aggregates separate from raw turn payloads.

**SWE-bench Workspace Setup Is Clone-Heavy:**
- Problem: each run creates a fresh git clone of the cached repo into a new workspace.
- Files: `src/psc/swebench/workspace.py`, `src/psc/swebench/solver.py`
- Cause: `prepare_instance_workspace()` always clones `repo_cache_dir` into a unique `workspaces/` directory.
- Improvement path: use lightweight worktrees or snapshot-based workspace reuse, and garbage-collect old workspaces automatically.

## Fragile Areas

**Solver JSON Parsing Has No Repair Loop:**
- Files: `src/psc/swebench/solver.py`, `src/psc/swebench/prompts.py`
- Why fragile: a single malformed model response or stray brace causes `_parse_action()` to raise and abort the run.
- Safe modification: add JSON schema validation, a one-step repair prompt, and structured error recording before aborting the whole run.
- Test coverage: no repo-owned tests exercise malformed solver responses or partial JSON outputs.

**Benchmark Adapters Rewrite Rich Inputs into Narrow Text Traces:**
- Files: `src/psc/adapters/swe_bench.py`, `src/psc/adapters/agent_reward_bench.py`, `src/psc/adapters/weblinx.py`
- Why fragile: adapters collapse structured benchmark state into textual turns, truncate long browser / AXTree / DOM content, and often clear `expected_constraints`, `expected_next_step`, and `success_keywords`.
- Safe modification: version the adapted schema, preserve more raw fields in machine-readable form, and record an explicit fidelity contract per benchmark.
- Test coverage: no adapter regression suite verifies that imported traces preserve evaluation-relevant semantics.

**Official Harness Compatibility on Windows Depends on a Shim:**
- Files: `src/psc/swebench/evaluation.py`, `shims/resource.py`
- Why fragile: `_harness_env()` prepends `shims/` to `PYTHONPATH` so a fake `resource` module stands in for Unix behavior.
- Safe modification: keep harness execution isolated from the main environment, and verify Linux vs Windows parity on at least one known instance before trusting results.
- Test coverage: no parity checks exist around the shimmed harness path.

## Scaling Limits

**Result Artifacts Grow Inside the Repo Itself:**
- Current capacity: workable for mock traces, smoke runs, and a small number of collected SWE-bench instances.
- Limit: large benchmark imports and repeated solver runs expand `outputs/`, `data/benchmarks/swe_bench/collected_runs/`, `data/benchmarks/swe_bench/workspaces/`, and `data/hf_cache/` until the working tree becomes slow and noisy.
- Scaling path: move runtime artifacts to an external workspace root, add retention policies, and keep only manifests or summarized outputs under version control.

**Experiment Throughput Is Single-Threaded and Failure-Intolerant:**
- Current capacity: one process walks `methods x traces x checkpoints` sequentially in `src/psc/experiments/runner.py`, and one solver loop handles one workspace action at a time in `src/psc/swebench/solver.py`.
- Limit: long OpenAI or benchmark runs take wall-clock time linearly, and one API or subprocess failure can terminate the batch.
- Scaling path: add retries, resume checkpoints, and method / trace parallelism with per-run state isolation.

## Dependencies at Risk

**Model-Specific Rules Are Hardcoded to `gpt-5-mini`:**
- Risk: client validation is tied to specific API assumptions for one model name.
- Impact: model upgrades or provider changes can break valid configs or silently block new capabilities.
- Files: `src/psc/llm/client.py`, `configs/default.yaml`, `configs/experiment_openai.yaml`, `configs/swe_bench_small.yaml`
- Migration plan: move capability checks into data-driven config or provider capability discovery rather than string comparisons on `model_name`.

**SWE-bench Harness Revision Can Drift from Stored Results:**
- Risk: the repo vendors `third_party/SWE-bench`, but runtime evaluation depends on whatever `swebench` package is installed in the environment.
- Impact: official evaluation results can stop being reproducible across machines or over time.
- Files: `third_party/SWE-bench`, `src/psc/swebench/evaluation.py`
- Migration plan: pin one harness revision, install it through the project bootstrap, and record the harness commit in `evaluation_summary.json`.

## Missing Critical Features

**No Repo-Owned Regression Test Suite or CI Gate:**
- Problem: core algorithms, adapters, and solver safety checks have no automated regression barrier.
- Blocks: safe refactors of `src/psc/patch_ops.py`, `src/psc/context_classifier.py`, `src/psc/swebench/solver.py`, and `src/psc/adapters/*.py`.

**No Resume / Retry / Checkpoint Infrastructure for Long Runs:**
- Problem: API experiments and solver runs do not retry transient failures and do not resume from partial progress.
- Blocks: reliable multi-hour OpenAI runs and benchmark sweeps.
- Files: `src/psc/llm/client.py`, `src/psc/experiments/runner.py`, `src/psc/swebench/solver.py`

**No Artifact Hygiene Policy:**
- Problem: benchmark downloads, repo clones, workspaces, outputs, and caches accumulate in tracked project directories.
- Blocks: clean git workflows, reproducible storage budgets, and shared-team usage.
- Files: `.gitignore`, `outputs/`, `data/hf_cache/`, `data/benchmarks/swe_bench/`

## Test Coverage Gaps

**Core Compaction Semantics:**
- What's not tested: classification, patch inference, state merging, and token-budgeted rendering for compaction state.
- Files: `src/psc/context_classifier.py`, `src/psc/patch_ops.py`, `src/psc/merger.py`, `src/psc/compact_schema.py`
- Risk: small wording or formatting changes can silently change what gets preserved or dropped.
- Priority: High

**Solver Safety and Robustness:**
- What's not tested: shell allowlist enforcement, malformed action JSON handling, patch-application failure handling, and collector event growth.
- Files: `src/psc/swebench/solver.py`, `src/psc/collectors/swe_bench.py`
- Risk: unsafe commands, aborted runs, or misleading run records can slip in without detection.
- Priority: High

**Adapter Fidelity and Evaluation Integrity:**
- What's not tested: whether benchmark imports retain enough information for fair compaction and evaluation, and whether local and official evaluation summaries agree on the same task.
- Files: `src/psc/adapters/swe_bench.py`, `src/psc/adapters/agent_reward_bench.py`, `src/psc/adapters/weblinx.py`, `src/psc/swebench/evaluation.py`, `src/psc/validator.py`
- Risk: benchmark claims can diverge from the source datasets or from official scorers.
- Priority: High

---

*Concerns audit: 2026-03-25*
