# Roadmap: Prefix-Stable Compaction (PSC)

## Overview

This milestone turns the existing PSC prototype into a credible evaluation harness. The delivery order follows the research risk: first establish benchmark-faithful replay on real trajectories with fair cache and provenance handling, then harden adapter trustworthiness, then keep SWE-bench in a separate end-to-end lane, and only after that produce official-evaluation and paper-facing comparisons.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Benchmark-Faithful Replay** - Build the main replay lane for AgentRewardBench and WebLINX with fair cache and provenance metrics.
- [ ] **Phase 2: Adapter Fidelity Guardrails** - Prove imported traces preserve benchmark semantics and avoid gold leakage.
- [ ] **Phase 3: SWE-bench Trajectory Lane** - Collect real SWE-bench solver runs as PSC-native traces while keeping them separate from replay claims.
- [ ] **Phase 4: Official SWE-bench Hardening** - Run benchmark-native official evaluation when solver runs produce valid patches.
- [ ] **Phase 5: Ablations And Paper Reporting** - Package comparable summaries, slices, and paper-ready artifacts across replay and live lanes.

## Phase Details

### Phase 1: Benchmark-Faithful Replay
**Goal**: Researchers can run matched-method replay evaluation on real AgentRewardBench and WebLINX trajectories with fixed budgets, clear cache-metric provenance, and resumable artifacts.
**Depends on**: Nothing (first phase)
**Requirements**: REPL-01, REPL-02, REPL-04, CACH-01, CACH-02, CACH-03, CACH-04, FAIR-02, FAIR-03
**Success Criteria** (what must be TRUE):
  1. Researchers can run matched replay sweeps on adapted AgentRewardBench and WebLINX traces under fixed total compaction budgets and fixed recent-tail policies.
  2. Every scored turn records provider-measured `input_tokens`, `cached_tokens`, and latency when available, while proxy metrics remain clearly labeled as non-provider measurements.
  3. Replay artifacts expose prefix stability, prefix drift, reusable-prefix overlap, and run provenance for every trace and method.
  4. Interrupted replay sweeps can resume and still produce inspectable per-trace, per-method artifacts.
**Plans**: 3 plans

Plans:
- [ ] 01-01: Lock the replay protocol for AgentRewardBench and WebLINX, including checkpoint policy, budgets, and method parity.
- [ ] 01-02: Separate provider-measured cache metrics from proxy metrics and persist provenance-rich resumable artifacts.
- [ ] 01-03: Run the core replay lane for `no_compact`, `free_form_compact`, `psc_base`, and `psc_cache` on real trajectories.

### Phase 2: Adapter Fidelity Guardrails
**Goal**: Researchers can trust that adapted replay traces preserve benchmark meaning and do not leak gold data into prompts or compact state.
**Depends on**: Phase 1
**Requirements**: REPL-03, FAIR-01, FAIR-04
**Success Criteria** (what must be TRUE):
  1. Adapted AgentRewardBench and WebLINX traces preserve source turn order, checkpoint semantics, and benchmark metadata needed for replay.
  2. Fixture or regression checks prove adapters do not leak gold outputs, labels, or patches into prompts or compact state.
  3. Regression checks fail when benchmark-critical fields are dropped, reordered, or mutated during adaptation.
**Plans**: 2 plans

Plans:
- [ ] 02-01: Define adapter fidelity contracts for replay-critical metadata, ordering, and no-leak invariants.
- [ ] 02-02: Add fixture-based regression coverage for AgentRewardBench and WebLINX imports.

### Phase 3: SWE-bench Trajectory Lane
**Goal**: Researchers can collect real SWE-bench solver trajectories into PSC-native traces without mixing solver-loop claims into replay conclusions.
**Depends on**: Phase 2
**Requirements**: SWEB-01, SWEB-03
**Success Criteria** (what must be TRUE):
  1. Researchers can collect real SWE-bench solver trajectories into replayable PSC-native traces plus operational event logs.
  2. Collected SWE-bench traces can flow back through the standard replay pipeline without a separate trace schema.
  3. Solver-loop artifacts are labeled and stored as a distinct end-to-end lane rather than merged into replay headline results.
**Plans**: 2 plans

Plans:
- [ ] 03-01: Harden SWE-bench trace collection so solver runs emit replayable traces and append-only event artifacts.
- [ ] 03-02: Separate SWE-bench end-to-end lane metadata and storage from replay evaluation outputs.

### Phase 4: Official SWE-bench Hardening
**Goal**: Researchers can run official SWE-bench evaluation reproducibly whenever a solver run produces a valid patch artifact.
**Depends on**: Phase 3
**Requirements**: SWEB-02
**Success Criteria** (what must be TRUE):
  1. When a solver run yields a valid patch artifact, researchers can invoke the official SWE-bench harness and capture benchmark-native results.
  2. Official harness outputs are stored with enough runtime provenance to distinguish them from local smoke checks and replay-only metrics.
**Plans**: 2 plans

Plans:
- [ ] 04-01: Harden patch artifact packaging, harness invocation, and failure handling for official evaluation.
- [ ] 04-02: Capture reproducible official-eval outputs with explicit environment and harness provenance.

### Phase 5: Ablations And Paper Reporting
**Goal**: Researchers can generate paper-ready comparisons that separate replay continuity evidence from live benchmark success and include compaction-focused ablations.
**Depends on**: Phase 4
**Requirements**: ANLY-01, ANLY-02, ANLY-03
**Success Criteria** (what must be TRUE):
  1. Researchers can generate a comparable summary table for `no_compact`, `free_form_compact`, `psc_base`, and `psc_cache`.
  2. Reports can slice outcomes by benchmark, trace, and method instead of collapsing everything into one average.
  3. Final artifacts clearly distinguish replay-continuity metrics from live benchmark-success metrics.
  4. The milestone produces paper-ready ablation and reporting artifacts focused on compaction behavior rather than a general agent-platform story.
**Plans**: 2 plans

Plans:
- [ ] 05-01: Build cross-phase summary tables and slice reports for replay and official-eval lanes.
- [ ] 05-02: Run compaction-focused ablations and package paper-ready artifacts plus narrative summaries.

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Benchmark-Faithful Replay | 0/3 | Not started | - |
| 2. Adapter Fidelity Guardrails | 0/2 | Not started | - |
| 3. SWE-bench Trajectory Lane | 0/2 | Not started | - |
| 4. Official SWE-bench Hardening | 0/2 | Not started | - |
| 5. Ablations And Paper Reporting | 0/2 | Not started | - |
