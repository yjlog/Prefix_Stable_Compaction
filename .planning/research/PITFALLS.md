# Domain Pitfalls

**Domain:** Prefix-Stable Compaction (PSC) evaluation for long-horizon LLM agents
**Researched:** 2026-03-25

## Critical Pitfalls

### Pitfall 1: Claiming cache-reuse wins from simulated metrics instead of provider-reported usage
**Confidence:** HIGH
**What goes wrong:** Results are presented as "cache reuse" improvements even when `cached_tokens`, latency, or success are estimated heuristically rather than measured from the provider.
**Why it happens:** The current repo falls back to `estimate_cached_tokens()` and `estimate_latency_ms()` in `src/psc/experiments/runner.py`, and the validator in `src/psc/validator.py` uses heuristic overlap rather than executable task completion.
**Consequences:** The paper claim becomes much stronger than the evidence. A reviewer can correctly say the project measured prompt-shape proxies, not real cache behavior.
**Prevention:** Treat provider usage fields as the only source for cache-reuse claims. Split outputs into two classes:
- `simulated / offline proxy`
- `provider-measured cache`
- `official benchmark-scored task success`
Only the second class should support claims about cache reuse.
**Detection:** Any headline table that mixes `estimated_cached_tokens` with provider `cached_tokens`, or uses heuristic `task_success` next to harness-scored results, is invalid.

### Pitfall 2: Warm-cache vs cold-cache unfairness
**Confidence:** HIGH
**What goes wrong:** PSC is run after its prefix has already been cached, while baselines or alternate methods pay cold-start costs. The apparent benefit is then an artifact of run order, not prompt design.
**Why it happens:** Prompt caching is stateful and temporal. OpenAI, Anthropic, and Bedrock all require stable reusable prefixes, but caches are only useful after earlier requests have populated them. Anthropic explicitly notes that a cache entry is only available after the first response begins.
**Consequences:** A method can "win" purely because it went second, because requests were serialized differently, or because the cache was pre-warmed by prior trials.
**Prevention:** Run two explicitly separate protocols:
- `cold-start`: every method starts with empty cache state
- `warm-cache`: every method gets the same warm-up sequence before measurement
Also randomize method order, or isolate each method with a unique cache namespace/key so cross-method warming cannot occur.
**Detection:** Large first-run penalty differences, order-sensitive results, or win/loss flips when method order changes.

### Pitfall 3: Treating provider cache metrics as cross-provider comparable
**Confidence:** HIGH
**What goes wrong:** `cached_tokens` from OpenAI are compared directly to Anthropic `cache_read_input_tokens` or Bedrock checkpoint read/write behavior as if they represented the same mechanism.
**Why it happens:** The metrics sound similar but the semantics differ:
- OpenAI uses automatic exact-prefix caching and exposes `cached_tokens` plus `prompt_cache_key` / `prompt_cache_retention`.
- Anthropic requires explicit `cache_control` breakpoints, has write and read token accounting, and special invalidation rules around tools and thinking blocks.
- Bedrock exposes model-specific checkpoint minimums, TTLs, automatic vs explicit behavior, and cross-region effects.
**Consequences:** Cross-provider tables overstate generality. A PSC method may be "cache-friendly" for one provider's semantics and neutral or harmful for another's.
**Prevention:** Make provider claims provider-scoped. Report one section per provider, with provider-native metrics and caveats. Only claim portability at the level of prompt-shape properties such as prefix stability, not cache economics.
**Detection:** A single aggregate "cache hit ratio" spanning OpenAI, Anthropic, and Bedrock without provider-specific notes is a red flag.

### Pitfall 4: Benchmark mismatch between replay traces and executable task success
**Confidence:** HIGH
**What goes wrong:** Replay experiments over traces are treated as proof that PSC preserves real task performance.
**Why it happens:** Replay is much cleaner than solver-in-the-loop evaluation, but it mostly measures next-step continuity under a fixed trajectory. It does not measure whether the agent can still recover, branch, repair mistakes, or finish the task in a live environment.
**Consequences:** PSC may look strong on "follow the demonstrated path" but fail once the agent needs to search, backtrack, or repair state in the wild.
**Prevention:** Separate claims:
- Replay: continuity / state-retention / cache-shape evidence
- Live benchmark execution: true task completion evidence
Do not let replay-only results carry statements like "improves agent success" without executable validation.
**Detection:** A benchmark section reports trace-replay scores but the conclusion language shifts to "solves more tasks" or "maintains agent capability."

### Pitfall 5: Using WebLINX or web-agent judge datasets as if they were direct PSC task-success benchmarks
**Confidence:** HIGH
**What goes wrong:** WebLINX or AgentRewardBench-derived traces are treated as direct evidence that PSC improves end-to-end web-agent execution.
**Why it happens:** WebLINX is an action-prediction benchmark over rich inputs such as HTML, screenshots, and interaction history. AgentRewardBench evaluates automatic evaluation of web-agent trajectories, not core browser control ability itself.
**Consequences:** The experiment answers a narrower question than the paper claims. PSC may preserve text history while dropping the exact multimodal or evaluator-facing evidence that those benchmarks actually depend on.
**Prevention:** Use each benchmark for the thing it was built to measure:
- WebLINX replay for action-prediction continuity under preserved multimodal state
- AgentRewardBench for judge robustness or evaluation fidelity, not primary agent capability
If the repo adapts them into text traces, state clearly that this is a derived replay benchmark, not the original task.
**Detection:** Tables labeled "web agent success" that were computed from text-only adapted traces rather than browser execution or benchmark-native scoring.

### Pitfall 6: Adapter-induced benchmark corruption
**Confidence:** HIGH
**What goes wrong:** Adaptation to PSC-native traces removes or flattens benchmark-critical structure, changing the task before evaluation even begins.
**Why it happens:** The local codebase already flags this risk: adapters can collapse structured benchmark state into narrow text traces, truncate HTML / browser context, and clear fields like `expected_constraints` or `expected_next_step`.
**Consequences:** PSC may appear to work because the task was simplified, or appear to fail because key structured evidence was discarded before compaction.
**Prevention:** Treat adapter fidelity as part of the benchmark contract. For every adapted benchmark:
- preserve raw fields alongside the text rendering
- version the adapted schema
- write regression fixtures proving the adapted trace still supports the original evaluation target
**Detection:** Missing screenshots, missing DOM/AXTree/raw tool state, empty evaluation fields after import, or unexplained accuracy shifts between raw and adapted runs.

### Pitfall 7: Confounding compaction quality with solver quality
**Confidence:** HIGH
**What goes wrong:** PSC is judged by end-to-end SWE-bench performance even when the dominant bottleneck is the solver loop, JSON action parser, tool policy, or patch synthesis quality.
**Why it happens:** In this repo, solver robustness is still fragile, local evaluation can be environment-false, and official harness availability is conditional. A weak solver can easily swamp any benefit from better memory management.
**Consequences:** Good compaction can look useless; bad compaction can look acceptable if the solver already fails for unrelated reasons.
**Prevention:** Evaluate in stages:
1. replay continuity on real trajectories
2. solver-loop robustness and action-format reliability
3. official harness task success
Only after stages 1 and 2 are stable should solver-in-the-loop scores become primary PSC evidence.
**Detection:** High run-to-run solver variance, malformed tool JSON, many non-compaction failures, or no improvement from `no_compact` to oracle-like conditions.

### Pitfall 8: Ignoring benchmark contamination and benchmark revision drift
**Confidence:** MEDIUM
**What goes wrong:** SWE-bench results are treated as a stable, uncontaminated truth source.
**Why it happens:** Benchmark variants move quickly. OpenAI's February 23, 2026 analysis argues SWE-bench Verified is increasingly contaminated and recommends SWE-bench Pro for frontier reporting. Independent of that claim, benchmark subsets, harness revisions, and public scoring conventions have already shifted over time.
**Consequences:** Apparent gains may reflect training exposure, flawed tests, or benchmark-version selection rather than real PSC value.
**Prevention:** Pin and record:
- benchmark name and exact split
- dataset revision / commit
- harness revision
- model snapshot date
Treat contamination-sensitive benchmarks as supporting evidence, not the sole proof.
**Detection:** Reported scores that cannot be reproduced because the split, harness commit, or benchmark revision was not logged.

### Pitfall 9: Provider-side truncation or hidden context management masquerading as PSC
**Confidence:** HIGH
**What goes wrong:** The provider silently truncates earlier conversation state, or applies its own internal context management, and the project then attributes the outcome to PSC.
**Why it happens:** OpenAI's Responses API supports `truncation: auto`, which drops items from the beginning if input exceeds the context window. Provider-managed context features can therefore change prompt contents independently of PSC.
**Consequences:** The evaluation stops being "PSC vs baseline" and becomes "PSC plus provider truncation policy vs baseline plus provider truncation policy."
**Prevention:** Disable automatic truncation during PSC evaluation unless a specific ablation is measuring it. Log the exact request payload shape and fail closed when prompts exceed the budget.
**Detection:** Prompt-token plateaus near context limits, unexplained losses of early-turn content, or different outcomes when only truncation mode changes.

### Pitfall 10: TTL, concurrency, and routing artifacts being mistaken for prefix quality
**Confidence:** HIGH
**What goes wrong:** PSC appears stronger or weaker because of cache expiration windows, parallel scheduling, or backend routing behavior rather than better prompt stability.
**Why it happens:** Cache behavior is temporal. Anthropic and Bedrock default to short TTL windows; OpenAI documents routing and usage limits around cache optimization; Bedrock notes that cross-region inference can increase cache writes.
**Consequences:** Results become very sensitive to queue timing, batch size, and experimental orchestration. A "cache-preserving" method may fail simply because the run lasted longer than the TTL.
**Prevention:** Record and control:
- inter-request delay
- concurrency level
- TTL / retention mode
- region / endpoint
- cache namespace
Measure warm-up and steady-state separately.
**Detection:** Cache-hit curves collapse after idle gaps, differ across parallel vs sequential runs, or change when the same prompts are replayed in a different region.

### Pitfall 11: Oracle leakage from mock traces and reference responses
**Confidence:** HIGH
**What goes wrong:** Offline or mock experiments accidentally use the gold next step or assistant response as part of generation or validation, inflating apparent quality.
**Why it happens:** The current repo can propagate `reference_response` through the client and validator paths, and local concerns already note that mock runs can leak the gold assistant response.
**Consequences:** Offline baselines become unusable as scientific evidence. Even weak methods can look competitive.
**Prevention:** Rename all gold-response fallbacks to explicit oracle mode, disable them in default research configs, and watermark every result bundle with `oracle_assist_used: true/false`.
**Detection:** Mock runs that are suspiciously fluent or near-perfect, or configs that produce high quality without provider calls.

### Pitfall 12: Fairness violations in token-budgeting and checkpoint placement
**Confidence:** HIGH
**What goes wrong:** PSC gets a different effective context budget, different tail length, different compaction trigger cadence, or different tool/system prefix than the baselines.
**Why it happens:** Structured methods are easy to "help" accidentally by giving them more stable prefix space or moving hard content out of the budgeted region.
**Consequences:** The comparison no longer isolates compaction method. It instead compares different prompt budgets and different information allocations.
**Prevention:** Hold constant:
- total request token budget
- raw-tail budget
- compaction trigger schedule
- model, reasoning settings, tools, and system instructions
If PSC reserves a structured state block, count those tokens against the same total budget.
**Detection:** A method has lower raw-tail pressure only because its compact state was excluded from the formal budget.

## Moderate Pitfalls

### Pitfall 1: Prefix-stability metrics that reward formatting sameness instead of useful sameness
**Confidence:** MEDIUM
**What goes wrong:** The metric favors textual stability even when the stable prefix contains stale, irrelevant, or redundant content.
**Prevention:** Pair prefix-stability metrics with task-preservation and update-accuracy checks. Stable but wrong is a failure.

### Pitfall 2: Overfitting PSC heuristics to synthetic cue phrases
**Confidence:** HIGH
**What goes wrong:** Durable/episodic/volatile extraction works on mock traces but not on real collected trajectories.
**Prevention:** Build trace-level regression fixtures from real benchmark runs and score extraction accuracy explicitly.

### Pitfall 3: Local fallback SWE-bench tests being mistaken for official benchmark truth
**Confidence:** HIGH
**What goes wrong:** Local `pytest` outcomes are reported as if they were official benchmark resolution.
**Prevention:** Report local selected-test results only as smoke checks. Official benchmark claims should come from the official harness with pinned revision metadata.

## Minor Pitfalls

### Pitfall 1: Artifact sprawl changing results indirectly
**Confidence:** MEDIUM
**What goes wrong:** Cached datasets, workspaces, and outputs inside the repo create noisy runs, stale inputs, and difficult provenance.
**Prevention:** Move large artifacts outside the git tree and record manifest files in-repo instead of raw runtime state.

### Pitfall 2: Missing regression tests around compaction semantics
**Confidence:** HIGH
**What goes wrong:** Small edits to patch inference, merging, or rendering silently change what PSC preserves.
**Prevention:** Add regression tests for classification, patch ops, merge behavior, adapter fidelity, and cache-metric labeling before expanding the benchmark matrix.

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Replay protocol | Mixing simulated and provider-measured cache metrics in one headline table | Hard-separate proxy metrics from provider metrics in schemas, file names, and plots |
| OpenAI evaluation | Attributing `cached_tokens` changes to PSC while `prompt_cache_key`, retention, or truncation settings also changed | Freeze all request settings except compaction method and log raw usage fields |
| Cross-provider study | Claiming one universal cache-win number across OpenAI, Anthropic, and Bedrock | Publish provider-specific sections and treat "prefix stability" as the portable layer |
| WebLINX import | Dropping screenshots / HTML / DOM structure and still calling the task "WebLINX" | Label it as an adapted text-replay variant and preserve raw multimodal fields |
| AgentRewardBench usage | Using it as primary agent-success evidence instead of evaluator-fidelity evidence | Reframe it as a judge/evaluation benchmark or omit it from success claims |
| SWE-bench near-term work | Letting solver fragility dominate the signal before replay evaluation is stable | Make replay on real trajectories the near-term mainline; use solver-in-the-loop only after robustness gates |
| SWE-bench reporting | Reporting local selected-test results as official success | Require official harness for external claims and log harness revision + Docker environment |
| Mock/offline iteration | Gold-response leakage creating unrealistically strong baselines | Move oracle paths behind explicit configs and exclude them from comparison tables |
| Long-running experiments | TTL expiry and schedule effects washing out true prefix quality | Control inter-request timing, concurrency, and retention; report warm-up vs steady-state separately |
| Metrics/plots | Using a single score that hides tradeoffs among cache reuse, continuity, and real task success | Report a minimal metric panel: provider cache read, task preservation, official success, cost, latency |

## Sources

- Project context: `.planning/PROJECT.md`, `.planning/codebase/CONCERNS.md`, `.planning/codebase/TESTING.md`, `README.md` (HIGH)
- OpenAI Responses API reference: https://platform.openai.com/docs/api-reference/responses/compact?api-mode=responses (HIGH)
- OpenAI prompt caching guide: https://platform.openai.com/docs/guides/prompt-caching (HIGH for cache semantics; accessed via search snippet because the docs site redirected unpredictably)
- Anthropic prompt caching docs: https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching (HIGH)
- Amazon Bedrock prompt caching docs: https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html (HIGH)
- WebLINX website/docs: https://mcgill-nlp.github.io/weblinx/ and https://mcgill-nlp.github.io/weblinx/docs/core/ (HIGH for benchmark/task framing)
- WebLINX repository: https://github.com/McGill-NLP/weblinx (MEDIUM)
- AgentRewardBench paper abstract/search evidence: https://arxiv.org/abs/2504.08942 (MEDIUM; used only for benchmark intent framing)
- OpenAI analysis of SWE-bench Verified contamination: https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/ (MEDIUM; authoritative for OpenAI's recommendation, not the only word on the benchmark)

## Bottom Line

The biggest roadmap mistake would be to let PSC claim three things at once from one experiment: better cache reuse, preserved task ability, and benchmark gains. Those must be separated. The safest near-term path is:

1. provider-measured replay experiments on real trajectories for cache semantics
2. adapter-fidelity checks so imported benchmarks still mean what they originally meant
3. official-harness or benchmark-native execution only after solver robustness is no longer the dominant source of variance
