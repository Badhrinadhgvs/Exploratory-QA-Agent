# Exploratory QA Agent — Architecture Implementation Plan

This plan deliberately describes work sequencing only. It does not authorize infrastructure beyond PostgreSQL, persistent local artifact storage, FastAPI, and asynchronous worker processes.

## Phase 0 — Architecture foundations

**Deliverables:** domain vocabulary, configuration schema, policy snapshot format, stable IDs, lifecycle state diagrams, structured log/event schema, and interface contracts for `JobQueue`, `ArtifactStore`, `Planner`, and `SecretProvider`.

**Exit criteria:** approved schemas represent all API, queue, trace, evidence, and review data without storing secrets.

## Phase 1 — Control plane and durable state

**Deliverables:** FastAPI target/run/review/read endpoints; PostgreSQL migrations; authorization model; run/job lifecycle; PostgreSQL claim/lease/retry/recovery queue; cancellation semantics.

**Exit criteria:** a worker simulator can claim and recover jobs exactly once from the logical perspective, including expired leases, retry limits, and cancellation.

## Phase 2 — Isolated browser execution and observation

**Deliverables:** sandboxed worker runtime; async Playwright Chromium lifecycle; disposable context/session factory; bounded semaphores; sequential per-context executor; normalized observer events; local artifact adapter.

**Exit criteria:** a controlled target produces ordered, redacted action traces and attached screenshots/trace artifacts without violating configured boundaries.

## Phase 3 — Planning and deterministic safety

**Deliverables:** sanitized page-state model; schema-constrained planner adapter; deterministic policy filter; action classification; exploration frontier/deduplication; deterministic fallback planner.

**Exit criteria:** unsafe proposals are recorded as skipped and cannot reach Playwright; independent safe branches stay within configured concurrency and dependent actions remain ordered.

## Phase 4 — Judgment, replay, and minimization

**Deliverables:** versioned deterministic predicates and signatures; candidate lifecycle; fresh-context replay jobs; delta-debugging engine; artifact completeness guard.

**Exit criteria:** seeded failures become validated only after replay; non-recurrences become inconclusive; minimization preserves the same predicate and keeps its evidence.

## Phase 5 — Triage, exports, and observability

**Deliverables:** finding/report views; review decisions; JSON/Markdown manual export; project-scoped artifact access; dashboards/read models for progress, budgets, and terminal reasons; structured logs and correlation IDs.

**Exit criteria:** an independent reviewer can reproduce an accepted seeded finding from its report and evidence without operator assistance.

## Phase 6 — Evaluation and hardening

**Deliverables:** versioned evaluation corpus, scoring pipeline, failure-injection tests, policy/security tests, performance/budget tests, and pilot runbook.

**Exit criteria:** acceptance criteria in `docs/product/ACCEPTANCE_CRITERIA.md` are demonstrated on an agreed authorized fixture suite, including the 80% reachable-defect target and retained evidence checks.

## Cross-cutting implementation rules

- Use migrations for every database schema change; do not let worker code mutate schema.
- Preserve append-only execution traces; mutable read models may be rebuilt from authoritative records.
- Maintain contract tests for `JobQueue` and `ArtifactStore`, so PostgreSQL/local storage can later be replaced without domain changes.
- Treat action policies, judgment predicates, and artifact redaction rules as versioned data; store their applied version on every run/finding.
- Test cancellation, timeouts, lost leases, browser crashes, and artifact-write failures before adding planner sophistication.
- Do not add Redis, Kubernetes, microservices, or issue-tracker automation until measurements demonstrate a documented need.
