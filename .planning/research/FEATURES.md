# Feature Landscape

**Domain:** Compaction-focused research prototype for long-horizon LLM traces
**Researched:** 2026-03-25
**Overall confidence:** HIGH for table-stakes evaluation needs, MEDIUM for differentiators

## Recommendation

The next milestone should be evaluation-heavy, not method-heavy. PSC already has methods, baselines, adapters, and partial SWE-bench support; the missing credibility layer is fair, benchmark-faithful, reproducible measurement.

## Table Stakes

Features a serious PSC prototype should have before claiming meaningful research results.

| Feature | Why Expected | Complexity | Confidence | Notes |
|---------|--------------|------------|------------|-------|
| Benchmark-faithful replay on real trajectories | Mock traces are fine for smoke tests, but compaction claims need real multi-turn traces with preserved semantics. | Med | HIGH | Treat WebLINX 1.1 / BrowserGym, AgentRewardBench cleaned trajectories, and collected SWE-bench runs as first-class inputs. Freeze original turn order, checkpoint locations, and benchmark metadata. |
| Matched-budget paired comparison harness | Compaction methods are only comparable when model, decoding settings, prompt layout rules, and token budgets are held constant. | Med | HIGH | Run the same trace under the same conditions for every method. Compare paired per-trace deltas, not separate aggregate runs. |
| Real-vs-simulated metric provenance | Current PSC metrics mix approximations with provider data. A serious prototype must separate them. | Med | HIGH | Record provider-reported `cached_tokens`, prompt tokens, and latency when available; keep simulated cache and validation metrics in a separate lane with explicit labels. |
| Benchmark-native scoring integration | Research claims need official or benchmark-native outcome signals, not only local heuristics. | High | HIGH | Support official SWE-bench harness reporting, AgentRewardBench-style judge scoring for evaluation experiments, and explicit WebLINX version-compatible reporting. |
| Adapter fidelity and no-leak regression tests | Trace conversion errors and gold leakage can invalidate the whole benchmark story. | High | HIGH | Add regression fixtures proving imports preserve task semantics and do not leak gold patches, gold assistant outputs, or hidden labels into prompts. |
| Checkpointed, resumable experiment sweeps | Real runs are long and expensive; without resume and manifests, results are brittle and hard to reproduce. | Med | HIGH | Persist run manifests with dataset version, adapter version, model version, prompt hash, seed, budget, and scorer version. Resume by trace and method. |
| Statistical and slice reporting | Research prototypes need more than a single average. | Med | HIGH | Report paired deltas, confidence intervals or bootstrap intervals, and slices by benchmark, trace length, compaction budget, and failure mode. |
| Human-inspectable compaction artifacts | Compaction systems are hard to debug if you cannot inspect what was preserved, dropped, or reordered. | Low | HIGH | Save prompt sections, compact-state diffs, compaction trigger points, and scorer outputs per trace for auditability. |

## Differentiators

Capabilities that would make PSC notably stronger than a generic benchmark runner.

| Feature | Value Proposition | Complexity | Confidence | Notes |
|---------|-------------------|------------|------------|-------|
| Prefix-stability calibration lane | Shows whether PSC's claimed cache-preservation actually maps to provider cache hits. | Med | HIGH | Correlate exact shared-prefix length and section-level drift with real `cached_tokens` on repeated runs. This is the most PSC-specific differentiator. |
| State-fidelity evaluator | Measures whether the compacted state preserved the right facts, constraints, failures, and next steps, not just whether the model produced a plausible answer. | High | MEDIUM | Build a small hand-labeled evaluation set over real traces and score compact-state retention directly. This is more informative than output-only accuracy. |
| Counterfactual layout experiments | Separates information retention from cache retention. | Med | MEDIUM | Replay identical compacted content under prefix-stable and semantically equivalent reordered layouts to isolate the effect of prefix stability itself. |
| Judge-disagreement audit lane | Catches cases where keyword or rule-based validators mis-score trajectories. | Med | MEDIUM | Use AgentRewardBench-style judging or manual review on disagreement buckets instead of trusting one automatic scorer. |
| Cross-benchmark transfer matrix | Demonstrates whether PSC generalizes or overfits one trajectory family. | Med | MEDIUM | Hold one configuration mostly fixed and compare behavior across WebLINX, AgentRewardBench-derived traces, and collected SWE-bench runs. |
| Explicit ceiling/floor baselines | Makes experimental interpretation cleaner. | Low | MEDIUM | Add clearly labeled upper/lower bounds such as no compaction, free-form summary, and a tightly constrained oracle/offline ceiling that is never mixed into headline benchmark numbers. |

## Anti-Features

Features to explicitly not build in this milestone.

| Anti-Feature | Why Avoid | What to Do Instead | Confidence |
|--------------|-----------|-------------------|------------|
| A new full agent framework | It dilutes the compaction research question and turns the milestone into platform work. | Reuse trace replay and collected-run workflows; keep the unit of study as compaction under fixed trajectories. | HIGH |
| More compaction methods before evaluator hardening | Method count is not the bottleneck right now; evaluation credibility is. | Harden the measurement stack first, then add methods when the benchmark lane is trustworthy. | HIGH |
| Mixing solver quality gains with compaction gains | On SWE-bench especially, better patches may come from solver changes rather than compaction. | Report replay metrics separately from solver-in-the-loop metrics and keep the latter clearly labeled as end-to-end. | HIGH |
| LLM judge or keyword validator as the sole source of truth | Automatic judges and rule-based scorers both have failure modes. | Use benchmark-native scorers first, then layer judge-based or heuristic metrics as secondary analysis. | HIGH |
| Benchmark-specific prompt hacks and per-instance special cases | They inflate headline numbers and destroy fair comparisons. | Keep method prompts generic and put benchmark-specific logic only in adapters and scorer wrappers. | HIGH |
| Opaque server-side truncation or provider memory as the main method under study | It defeats the purpose of evaluating explicit PSC behavior. | If included at all, use it only as an external reference line, not the core contribution. | HIGH |
| Large dashboard or UX work | It burns milestone time without improving research validity. | Emit clean JSON/JSONL plus a compact markdown comparison report first. | HIGH |
| Training-heavy memory modules or RL loops | They break the project's API-feasible, modest-budget constraint. | Stay with inference-time compaction and evaluation-time ablations. | HIGH |

## Fairness Requirements

Every headline comparison should satisfy all of the following:

- Same trace set, same checkpoint policy, same benchmark split.
- Same model family/version, reasoning settings, max output tokens, and tool availability.
- Same prompt section contract, except for the compaction method under test.
- Fixed token or compaction budget per comparison bucket.
- Clear separation between provider-measured metrics and heuristic metrics.
- Explicit benchmark/scorer versioning in output artifacts.
- No gold leakage through adapters, mock clients, or validation hints.

## Feature Dependencies

```text
Adapter fidelity tests -> Benchmark-faithful replay -> Benchmark-native scoring
Run manifest + resume support -> Matched-budget paired harness -> Statistical reporting
Provider usage capture -> Prefix-stability calibration lane
Collected SWE-bench trajectories -> Official harness scoring -> End-to-end solver analysis
Human-inspectable artifacts -> Judge-disagreement audit lane -> Manual error analysis
```

## MVP Recommendation

Prioritize:

1. Benchmark-faithful replay plus adapter fidelity tests.
2. Matched-budget paired evaluation with real-vs-simulated metric provenance.
3. Benchmark-native scoring integration and slice/statistical reporting.
4. One PSC-specific differentiator: prefix-stability calibration against real cache hits.

Defer:

- Stronger solver policies for SWE-bench: too much solver noise for this milestone.
- New compaction algorithms: the repo already has enough methods for a credible first evaluation milestone.
- UI-heavy reporting: artifact rigor matters more than presentation.

## Sources

- Project context: `.planning/PROJECT.md`
- Codebase risks and gaps: `.planning/codebase/ARCHITECTURE.md`, `.planning/codebase/CONCERNS.md`, `README.md`
- OpenAI Prompt Caching docs: https://developers.openai.com/api/docs/guides/prompt-caching
  - Used for exact-prefix and `cached_tokens` requirements.
- SWE-bench official repository: https://github.com/SWE-bench/SWE-bench
  - Used for official harness and Docker-based reproducibility expectations.
- WebLINX official repository: https://github.com/McGill-NLP/weblinx
  - Used for current WebLINX 1.1 / BrowserGym positioning and reporting guidance.
- AgentRewardBench paper page: https://huggingface.co/papers/2504.08942
  - Used for the benchmark's emphasis on evaluator reliability and rule-based underreporting.
- AgentRewardBench official repository: https://github.com/McGill-NLP/agent-reward-bench
  - Used for cleaned-trajectory, judge, and scoring workflow expectations.
