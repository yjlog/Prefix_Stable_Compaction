# Prefix-Stable Compaction (PSC)

## What This Is

Prefix-Stable Compaction (PSC) is a research prototype for evaluating context compaction strategies in long-horizon LLM agents, with a specific emphasis on preserving prompt-cache reuse. This repository provides a modular Python scaffold for replaying traces, comparing structured PSC methods against baseline compaction methods, and extending experiments to real benchmark trajectories such as SWE-bench, AgentRewardBench, and WebLINX.

## Core Value

Demonstrate that structured, prefix-stable compaction can reduce effective context cost without sacrificing task continuity, while creating better conditions for real prompt-cache reuse than free-form summarization.

## Requirements

### Validated

- ✓ Modular Python scaffold for compaction experiments with interchangeable methods, metrics, and prompt layout — existing
- ✓ OpenAI-compatible experiment path with real `cached_tokens` / latency capture and mock fallback — existing
- ✓ Benchmark trace adaptation for SWE-bench, AgentRewardBench, WebLINX, and generic trajectory formats — existing

### Active

- [ ] Establish a reproducible replay evaluation protocol on real multi-turn trajectories, especially AgentRewardBench and WebLINX
- [ ] Strengthen PSC evaluation so cache reuse, prefix stability, and task-preservation metrics are comparable under fixed compaction budgets
- [ ] Improve solver-in-the-loop benchmark support so SWE-bench runs can produce valid patches and official task-success results
- [ ] Prepare research artifacts, ablations, and result narratives suitable for a paper or proposal update

### Out of Scope

- Full agent framework redesign — the project is intentionally scoped to compaction behavior
- RL or training-heavy optimization loops — the prototype must remain API-feasible and modest-budget
- Provider-specific deep integration beyond lightweight client abstractions — portability matters for future experiments
- Using opaque server-side compaction as the primary method under study — it can be a reference point, but not the core contribution

## Context

This repository is already a brownfield research codebase with working PSC and baseline implementations under `src/psc/`, experiment runners under `src/psc/experiments/`, benchmark adapters under `src/psc/adapters/`, and a SWE-bench solver/evaluation path under `src/psc/swebench/`. The current project state includes a codebase map in `.planning/codebase/`, OpenAI Responses API integration in `src/psc/llm/client.py`, offline mock traces in `data/mock_traces/`, and imported benchmark data plus collected runs in `data/benchmarks/`.

The central research challenge is evaluation. PSC needs to be judged on multiple coupled dimensions at once: prompt length reduction, task-state retention, prefix stability, and provider-reported cache reuse. Mock traces were useful for bootstrapping, but the next stage must emphasize real multi-turn trajectories where compaction effects are meaningful and reproducible. SWE-bench support exists, but solver quality is currently a stronger bottleneck than compaction quality; near-term evaluation should therefore focus on replay experiments over real trajectories before relying on solver-in-the-loop benchmark success.

## Constraints

- **Tech stack**: Python 3.11+ with lightweight dependencies — the repo already uses `src/` layout, YAML configs, and minimal external services
- **Budget**: API-based experiments must remain modest-cost — repeated runs and long traces need deliberate sampling and fixed budgets
- **Scope**: Compaction only — experiments should not drift into building a full long-horizon agent platform
- **Evaluation**: Real cache reuse should rely on provider usage fields such as `cached_tokens` when available — local metrics alone are not sufficient
- **Reproducibility**: Benchmark adapters must preserve raw benchmark semantics — transformations should adapt format, not change task content
- **Platform**: SWE-bench official evaluation depends on Git, Docker, and external harness behavior — local Windows execution adds operational friction

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Keep the repository centered on compaction, not full agent design | Prevents scope creep and keeps experiments feasible | ✓ Good |
| Use a structured compact state with patch-style updates | This is the core research contribution relative to free-form summary rewriting | — Pending |
| Support both mock and real API execution paths | Allows local development without blocking on external APIs while still enabling realistic measurements | ✓ Good |
| Add benchmark adapters before optimizing a single benchmark harness | Real multi-turn traces are necessary to evaluate compaction cleanly | ✓ Good |
| Treat AgentRewardBench and WebLINX replay as the near-term primary evaluation path | They provide real or cleaned multi-turn trajectories with less solver noise than SWE-bench | — Pending |
| Keep server-side truncation/compaction out of the main method comparison | The research question is about explicit client-side PSC behavior, not opaque provider policies | ✓ Good |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `$gsd-transition`):
1. Requirements invalidated? -> Move to Out of Scope with reason
2. Requirements validated? -> Move to Validated with phase reference
3. New requirements emerged? -> Add to Active
4. Decisions to log? -> Add to Key Decisions
5. "What This Is" still accurate? -> Update if drifted

**After each milestone** (via `$gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check -> still the right priority?
3. Audit Out of Scope -> reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-03-25 after initialization*
