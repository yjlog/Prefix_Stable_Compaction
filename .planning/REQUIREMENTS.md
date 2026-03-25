# Requirements: Prefix-Stable Compaction (PSC)

**Defined:** 2026-03-25
**Core Value:** Demonstrate that structured, prefix-stable compaction can reduce effective context cost without sacrificing task continuity, while creating better conditions for real prompt-cache reuse than free-form summarization.

## v1 Requirements

### Replay Evaluation

- [ ] **REPL-01**: The project can run matched-method replay experiments over adapted real multi-turn traces from AgentRewardBench.
- [ ] **REPL-02**: The project can run matched-method replay experiments over adapted real multi-turn traces from WebLINX.
- [ ] **REPL-03**: Replay experiments preserve original trace order, checkpoint semantics, and benchmark metadata without changing task content.
- [ ] **REPL-04**: Replay runs are resumable and produce per-trace, per-method artifacts that are easy to inspect offline.

### Cache And Prompt Metrics

- [ ] **CACH-01**: When the provider exposes usage details, the project records measured `input_tokens`, `cached_tokens`, and latency for every scored turn.
- [ ] **CACH-02**: The project reports provider-measured cache metrics separately from heuristic or offline proxy metrics.
- [ ] **CACH-03**: The project computes prompt-structure metrics such as prefix stability, prefix drift, and reusable-prefix overlap for every method.
- [ ] **CACH-04**: Replay experiments can compare methods under fixed total compaction budgets and fixed recent-tail policies.

### Benchmark Fidelity And Fairness

- [ ] **FAIR-01**: Benchmark adapters preserve raw benchmark semantics and avoid gold leakage into prompts or compact state.
- [ ] **FAIR-02**: Method comparisons hold constant model family, reasoning settings, output caps, checkpoint policy, and non-method prompt sections.
- [ ] **FAIR-03**: Experiment outputs record enough provenance to reproduce a run, including dataset source, config, model, method, and metric provenance.
- [ ] **FAIR-04**: The project includes at least one regression or fixture-based check for adapter fidelity and no-leak guarantees.

### Reporting And Analysis

- [ ] **ANLY-01**: The project produces a comparable summary table for `no_compact`, `free_form_compact`, `psc_base`, and `psc_cache`.
- [ ] **ANLY-02**: The project can slice results by benchmark, trace, and method rather than only reporting one global average.
- [ ] **ANLY-03**: Output artifacts distinguish replay-continuity metrics from live benchmark success metrics.

### SWE-bench End-to-End Lane

- [ ] **SWEB-01**: The project can collect real SWE-bench solver trajectories into PSC-native traces for later replay analysis.
- [ ] **SWEB-02**: The project can run official-harness SWE-bench evaluation when a solver run produces a valid patch artifact.
- [ ] **SWEB-03**: SWE-bench solver-loop results are reported as a separate end-to-end lane, not merged into replay-only conclusions.

## v2 Requirements

### Stronger Evaluation And Scaling

- **EVAL-01**: Add paired statistical reporting such as bootstrap confidence intervals for major replay metrics.
- **EVAL-02**: Add a compact-state fidelity evaluation set that directly scores preserved facts, constraints, failures, and next steps.
- **EVAL-03**: Add cross-provider experimental lanes while keeping provider-specific cache claims separate.
- **EVAL-04**: Add a stronger SWE-bench solver policy that can reliably produce non-empty, benchmark-valid patches on a meaningful subset.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Full long-horizon agent platform redesign | The research contribution is compaction, not end-to-end agent architecture |
| Training-heavy memory modules, RL, or finetuning loops | Violates the modest-budget, API-feasible constraint |
| Opaque provider-side compaction as the primary method | Useful only as an external reference, not as the core PSC contribution |
| UI-heavy dashboards or productization work | Artifact quality and experiment validity matter more than presentation right now |
| Benchmark-specific hacks that change prompts or policies per instance | Would weaken fairness and research credibility |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| REPL-01 | Phase 1 | Pending |
| REPL-02 | Phase 1 | Pending |
| REPL-03 | Phase 2 | Pending |
| REPL-04 | Phase 1 | Pending |
| CACH-01 | Phase 1 | Pending |
| CACH-02 | Phase 1 | Pending |
| CACH-03 | Phase 1 | Pending |
| CACH-04 | Phase 1 | Pending |
| FAIR-01 | Phase 2 | Pending |
| FAIR-02 | Phase 1 | Pending |
| FAIR-03 | Phase 1 | Pending |
| FAIR-04 | Phase 2 | Pending |
| ANLY-01 | Phase 5 | Pending |
| ANLY-02 | Phase 5 | Pending |
| ANLY-03 | Phase 5 | Pending |
| SWEB-01 | Phase 3 | Pending |
| SWEB-02 | Phase 4 | Pending |
| SWEB-03 | Phase 3 | Pending |

**Coverage:**
- v1 requirements: 18 total
- Mapped to phases: 18
- Unmapped: 0

---
*Requirements defined: 2026-03-25*
*Last updated: 2026-03-25 after roadmap traceability mapping*
