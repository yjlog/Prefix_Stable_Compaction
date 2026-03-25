# Architecture Patterns

**Domain:** Research codebase for context-compaction replay experiments and benchmark adapters
**Researched:** 2026-03-25
**Confidence:** HIGH for repo-local boundaries, MEDIUM for later benchmark-scale evolution

## Recommended Architecture

Use a thin, file-based layered architecture centered on one canonical replay artifact: `Trace`.
Do not introduce a generic plugin system, service boundary, or database. The next phase should instead make the existing shape more explicit:

```text
raw benchmark data / collected trajectories
    -> adapters or collectors
    -> canonical Trace + optional append-only run events
    -> replay core
       -> checkpoint policy
       -> compaction method
       -> model client
       -> evaluator bundle
    -> result artifacts

solver/runtime benchmarks (SWE-bench)
    -> workspace + tool runtime
    -> collected Trace + events
    -> same replay core for comparison
    -> benchmark-specific formal evaluation
```

This shape best supports PSC because it preserves one comparable execution unit for all experiments, keeps benchmark-specific mess at the edges, and lets cache evaluation live in one place instead of being reimplemented in each runner.

### Component Boundaries

| Component | Responsibility | Communicates With |
|-----------|---------------|-------------------|
| `psc.types` / trace schema | Canonical `Trace`, `Turn`, `PromptSections`, `Usage`, result dataclasses | Adapters, collectors, replay core, evaluators |
| `psc.adapters` | Convert raw benchmark rows into canonical seed traces without changing task semantics | Trace schema, IO helpers |
| `psc.collectors` | Persist live benchmark trajectories as replayable traces plus append-only event logs | Trace schema, benchmark runtime, IO helpers |
| `psc.methods` + prompt/state helpers | Build prompt sections and maintain compaction state for one method | Trace schema, LLM client |
| `psc.method_registry` or `psc.methods.factory` | Own method registration and construction, independent of any runner | Replay core, solver runtime |
| `psc.replay` | Own checkpoint selection, turn execution, and run-level artifact assembly | Methods, LLM client, evaluators, writers |
| `psc.evaluation.replay` | Prefix stability, cache metrics, token accounting, replay-time validation, score aggregation | Replay core, trace schema |
| `psc.evaluation.benchmarks` | Benchmark-specific task-success logic such as SWE-bench local and official harness evaluation | Solver/runtime layer, collectors |
| `psc.llm` | Provider-specific request/response handling and provider-reported usage capture | Methods, replay core, solver runtime |
| `psc.benchmarks.swebench` | Workspace prep, tool loop, patch application, benchmark-specific prompts | Collectors, method factory, benchmark evaluators |
| `scripts/` | CLI-only argument parsing and workflow wiring | Config loaders and package APIs |

### Data Flow

**Replay experiments**

1. A benchmark adapter writes a canonical seed `Trace` JSON.
2. A replay runner loads the trace and asks a checkpoint policy which turns are scored.
3. A method instance builds prompt sections from stable prefix, compacted memory, recent tail, and current turn.
4. The model client executes the request and returns text plus provider usage when available.
5. Replay evaluators compute:
   - provider cache usage when present
   - estimated cache and latency only as fallback
   - prefix stability and drift
   - trace/reference-response validation
6. Writers persist turn-level and trace-level artifacts.

**Collected benchmark runs**

1. A benchmark runtime executes tools in a workspace and appends turns to a collected trace.
2. The collector writes two artifacts:
   - `trace.json` as the replayable canonical view
   - `events.jsonl` as the append-only operational log
3. That collected trace re-enters the standard replay runner without a second schema.

**Solver-loop benchmarking**

1. A solver runtime consumes a seed trace plus workspace metadata.
2. It uses the same method factory and prompt-building surface as replay, but owns action selection and tool execution itself.
3. After the loop, benchmark evaluation runs in a benchmark-specific evaluator, not in the replay core.

## Patterns to Follow

### Pattern 1: Canonical Trace, Optional Run Envelope
**What:** Keep `Trace` as the single interchange format for replay, imported benchmarks, and collected runs. Put runtime-only detail in an outer envelope such as collector metadata and `events.jsonl`, not into new core trace variants.
**When:** Always, unless a benchmark cannot be represented as ordered turns at all.
**Example:**
```python
@dataclass(slots=True)
class ReplayArtifact:
    trace: Trace
    run_metadata: dict[str, Any]
    events_path: str | None = None
```

This preserves the repo's strongest current property: everything can become a replay input.

### Pattern 2: Replay Core Separate From Benchmark Runtime
**What:** Put checkpoint iteration, method execution, usage capture, and replay scoring in `psc.replay`. Put workspaces, shell tools, patch application, and harness orchestration in `psc.benchmarks.swebench`.
**When:** Any time a benchmark needs external state, Docker, Git, browsers, or filesystem mutation.
**Example:**
```python
result = replay_runner.run_trace(trace, method_name="psc_cache")

solver_run = swebench_runtime.run_instance(seed_trace)
formal_eval = swebench_evaluator.evaluate(solver_run)
```

This avoids today's main leak: the SWE-bench solver importing `METHOD_REGISTRY` from the experiment runner.

### Pattern 3: Evaluation As A First-Class Package
**What:** Move replay scoring and benchmark scoring into dedicated evaluators, with explicit provenance for each metric.
**When:** For any metric that must remain comparable across methods or benchmarks.
**Example:**
```python
usage = usage_capture.from_response(api_response)
cache_score = replay_metrics.cache(usage=usage, fallback_prompt_pair=(prev_prompt, prompt))
task_score = reference_validator.score(trace=trace, response=text)
```

Recommended split:
- `psc.evaluation.replay_metrics`: tokens, cached tokens, prefix stability, latency summaries
- `psc.evaluation.reference_validation`: heuristic replay-task preservation checks
- `psc.evaluation.swebench`: local pytest and official harness integration

This is important because provider-reported `cached_tokens` and heuristic fallback estimates should not be treated as the same signal.

### Pattern 4: Registry Module, Not Runner-Owned Registry
**What:** Keep the simple registry pattern, but move it into its own module so both replay and solver code depend on a neutral factory.
**When:** Now. This is low-cost and removes unnecessary coupling immediately.
**Example:**
```python
method = build_method(method_name, compaction_config)
```

This keeps extensibility without introducing abstract factories or dynamic entry points.

## Anti-Patterns to Avoid

### Anti-Pattern 1: Runner-Centric God Module
**What:** Letting `ExperimentRunner` own method registry, checkpoint policy, evaluation calls, cache estimation, and artifact-writing conventions.
**Why bad:** Replay logic becomes the de facto dependency root, so solver/runtime code imports runner internals and future benchmark paths will keep accreting special cases.
**Instead:** Make the runner an orchestrator over `method_factory`, `checkpoint_policy`, `replay_evaluators`, and `artifact_writer`.

### Anti-Pattern 2: Benchmark Semantics Leaking Into Core Replay
**What:** Encoding SWE-bench workspace rules, WebLINX action assumptions, or AgentRewardBench judge semantics directly inside generic trace loading or generic evaluators.
**Why bad:** It breaks comparability and makes new benchmarks expensive to add.
**Instead:** Keep benchmark-specific logic in adapters, collectors, and benchmark evaluators; the replay core should only see canonical traces plus optional metadata fields it does not interpret deeply.

### Anti-Pattern 3: Mixing Estimated And Measured Cache Metrics
**What:** Collapsing provider-reported cache hits and local prefix-overlap estimates into one unlabeled number.
**Why bad:** It makes cache conclusions hard to trust and weakens paper-quality analysis.
**Instead:** Store both:
- `measured_cached_tokens`
- `estimated_cached_tokens`
- `cache_metric_source`

### Anti-Pattern 4: Premature Infrastructure
**What:** Adding job queues, service APIs, or a database for experiment state before the repo needs concurrent multi-user orchestration.
**Why bad:** It increases maintenance without improving research throughput.
**Instead:** Keep JSON/JSONL artifacts, deterministic config-driven scripts, and append-only logs.

## Scalability Considerations

| Concern | At 100 runs | At 10K runs | At 1M turns |
|---------|-------------|-------------|-------------|
| Artifact management | Flat JSON outputs are fine | Need manifest files and stable run IDs | Need partitioned output directories and summary indexes |
| Replay determinism | Manual config discipline is enough | Require explicit replay specs and seed/model metadata in every bundle | Require immutable manifests and rerun comparison tooling |
| Cache analysis | Per-turn usage fields are enough | Need measured-vs-estimated metric provenance in summaries | Need aggregate cache dashboards and sampling-aware analysis |
| Benchmark ingestion | One adapter per source is manageable | Need adapter contracts and schema fixtures | Need validation tooling to catch drift in upstream datasets |
| Solver-loop runtime | Ad hoc local runs are acceptable | Need collector envelopes and resumable run states | Need strict benchmark/runtime separation so replay does not inherit runtime complexity |

## Recommended Near-Term Repository Moves

1. Preserve `Trace` as the canonical replay unit and keep `trace.json` plus `events.jsonl` for collected runs.
2. Extract `METHOD_REGISTRY` into a neutral method-factory module used by both replay and SWE-bench code.
3. Create a small `psc.replay` package that owns checkpointing and run orchestration; leave scripts as thin wrappers.
4. Move replay metrics and heuristic validation into `psc.evaluation.replay`, and keep formal SWE-bench evaluation in `psc.evaluation.swebench`.
5. Add metric provenance fields so cache and latency analyses can distinguish measured API usage from local estimates.
6. Keep adapters thin and metadata-preserving; they should normalize format, not reinterpret benchmark success.

## Sources

- Local code inspection of `src/psc/experiments/runner.py`, `src/psc/swebench/solver.py`, `src/psc/collectors/swe_bench.py`, `src/psc/llm/client.py`, `src/psc/types.py` on 2026-03-25. Confidence: HIGH.
- OpenAI Prompt Caching guide: https://developers.openai.com/api/docs/guides/prompt-caching . Verified 2026-03-25. Confidence: HIGH.
- OpenAI Responses object reference: https://platform.openai.com/docs/api-reference/responses/object . Verified 2026-03-25. Confidence: HIGH.
- SWE-bench official repository README and evaluation usage: https://github.com/SWE-bench/SWE-bench . Verified 2026-03-25. Confidence: HIGH.
- SWE-bench experiments submission structure: https://github.com/SWE-bench/experiments . Verified 2026-03-25. Confidence: MEDIUM.
- WebLINX dataset card and BrowserGym integration notes: https://huggingface.co/datasets/McGill-NLP/WebLINX . Verified 2026-03-25. Confidence: MEDIUM.
- AgentRewardBench paper page: https://huggingface.co/papers/2504.08942 . Verified 2026-03-25. Confidence: MEDIUM.
