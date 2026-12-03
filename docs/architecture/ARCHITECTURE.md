# Exploratory QA Agent — MVP Architecture

## Status and decisions

This is the approved production-oriented, MVP-implementable design. The referenced `Exploratory_QA_Agent_End_to_End_Architecture.pdf` was not present in the repository at design time; this document applies the approved principles from its supplied description and the product requirements.

**Architecture style:** modular monolith: a FastAPI control-plane deployment, independent asynchronous worker processes, PostgreSQL, and local persistent artifacts behind a storage abstraction. Chromium is the sole MVP browser. Redis, Kubernetes, microservices, and issue-tracker integrations are deliberately excluded.

## 1. High-level architecture

```mermaid
flowchart LR
  U[QA engineer / reviewer] --> API[FastAPI input and API layer]
  API --> CP[Control plane]
  CP --> DB[(PostgreSQL)]
  CP --> FS[Artifact store interface]
  W[Async worker processes] --> DB
  W --> BS[Browser sandbox]
  BS --> PW[Playwright async / Chromium]
  W --> LLM[External LLM planner]
  W --> FS
  W --> CP
  CP --> R[Review and report API]
```

The API process owns configuration, authorization, run lifecycle, review, and read models. Workers own browser execution and never serve HTTP. PostgreSQL is the source of truth for control state, work claims, traces, findings, and artifact metadata. Filesystem artifact bytes are stored outside the database.

## 2. Component architecture and responsibilities

| Component | Responsibilities | MVP boundary |
| --- | --- | --- |
| Input/API layer | Versioned REST API, request validation, authentication/authorization, run status and review endpoints | FastAPI; no browser work in request handlers |
| Control plane | Validates target policies, creates runs and jobs, applies cancellation, aggregates status, exposes read models | Transactional PostgreSQL writes |
| PostgreSQL queue adapter | Enqueues jobs, atomically claims ready work, lease heartbeats, retry scheduling, stale-lease recovery | `FOR UPDATE SKIP LOCKED`; replaceable adapter interface |
| Async orchestrator | A worker’s run coordinator; maintains the frontier, plans tasks, enforces budgets, schedules independent tasks, and commits state | `asyncio.TaskGroup` and durable task records |
| Concurrency manager | Enforces process, run, target, and browser limits | `asyncio.Semaphore`; no unbounded `create_task` |
| Independent agent worker | Claims one leased job, executes it, writes trace/events, and releases/completes lease | Stateless apart from active leased work |
| Observer | Subscribes to Playwright page/context events; normalizes console, exception, request, response, navigation, and DOM observations | Observes; does not decide or navigate |
| LLM planner | Converts sanitized page/state summaries into candidate action plans and explanations | Proposer only; JSON schema output; no credentials/raw PII |
| Safety filter | Validates planned action against target policy, URL rules, budgets, risk class, and current state | Deterministic policy gate; deny by default |
| Playwright executor | Executes one approved action at a time, waits deterministically, captures before/after state and errors | Async Playwright, Chromium only |
| Browser sandbox | Disposable browser/context/session isolation and network/runtime restrictions | One isolated context per task; fresh replay contexts |
| Deterministic bug judgment engine | Converts normalized observations to candidate signatures and deterministic verdicts | Rules/thresholds, not LLM claims |
| Replay confirmation | Replays a candidate path in a fresh isolated environment to establish recurrence | At least one successful equivalent recurrence needed |
| Delta debugging | Minimizes confirmed reproduction actions while preserving deterministic failure predicate | Runs after confirmation only |
| Triage/reporting | Deduplicates, assigns evidence and confidence, supports reviewer decision, exports structured report | Manual review/export only |
| Artifact storage | Writes screenshots, traces, HAR/network excerpts, DOM snapshots, and report packages; records checksums | Local persistent volume behind `ArtifactStore` |
| Evaluation framework | Runs labeled scenarios, measures recall, precision, reproducibility, evidence completeness, and budgets | Separate evaluation datasets; never production run metrics alone |

## 3. Execution model

An exploration run creates durable jobs. A worker claims a job with a time-limited lease, heartbeat, and retry policy. Within a job, independent exploration branches may run concurrently up to semaphores. Within each browser context, dependent actions are strictly sequential: inspect → plan → safety check → execute → observe → persist.

```mermaid
flowchart TD
  J[Claim leased job] --> S[Create disposable context]
  S --> I[Observe page state]
  I --> P[LLM proposes action candidates]
  P --> F{Safety filter permits?}
  F -- no --> X[Persist skipped action]
  F -- yes --> E[Sequential Playwright action]
  E --> O[Observer normalizes events]
  O --> D{Deterministic candidate?}
  D -- no --> N[Persist trace / update frontier]
  D -- yes --> C[Create candidate finding]
  C --> RC[Fresh-context replay]
  RC --> V{Failure recurs?}
  V -- no --> IC[Mark inconclusive]
  V -- yes --> DD[Delta-debug reproduction]
  DD --> VR[Validated report]
  X --> N
  N --> P
```

## 4. Data flow

```mermaid
flowchart LR
  Config[Target configuration] --> Run[Run + policy snapshot]
  Run --> Queue[Durable job]
  Queue --> Worker
  Worker --> Trace[Structured trace events]
  Worker --> Artifacts[Evidence bytes]
  Worker --> Signals[Normalized observations]
  Signals --> Judge[Candidate signature / verdict]
  Judge --> Replay[Replay result]
  Replay --> Finding[Finding + report]
  Trace --> DB[(PostgreSQL)]
  Signals --> DB
  Finding --> DB
  Artifacts --> Local[Local persistent storage]
  Local --> Meta[Artifact metadata] --> DB
```

All write paths include `run_id`, correlation ID, timestamp, schema version, and redaction state. Artifacts are content-addressed by checksum and referenced from metadata; database rows never embed binary screenshots or traces.

## 5. Core domain model and database design

PostgreSQL is authoritative. UUIDv7 identifiers, UTC timestamps, JSONB only for versioned flexible payloads, and explicit relational columns for queryable lifecycle fields are recommended.

| Table | Key fields | Purpose |
| --- | --- | --- |
| `projects` | `id`, `name`, `owner_id` | Tenant/project boundary |
| `targets` | `id`, `project_id`, `base_url`, `policy_version`, `status` | Authorized application target |
| `target_policies` | `id`, `target_id`, `version`, allow/deny routes, action policy, budgets, secret refs | Immutable policy snapshot source |
| `test_accounts` | `id`, `target_id`, `secret_ref`, `role`, `status` | Secret reference only, never secret material |
| `runs` | `id`, `target_id`, `policy_snapshot_id`, `status`, budget fields, `cancel_requested_at` | Lifecycle aggregate |
| `jobs` | `id`, `run_id`, `kind`, `status`, `payload`, `available_at`, `lease_owner`, `lease_expires_at`, `attempt`, `max_attempts` | PostgreSQL queue and durable work |
| `exploration_states` | `id`, `run_id`, state fingerprint, URL, depth, status, parent action | Frontier and deduplication |
| `actions` | `id`, `run_id`, `state_id`, ordinal, proposed/action JSON, safety decision, outcome | Ordered execution history |
| `observations` | `id`, `run_id`, `action_id`, type, signature, normalized payload, severity | Console/network/page/browser signals |
| `findings` | `id`, `run_id`, signature, status, confidence, deterministic predicate, duplicate_of | Candidate and validated defects |
| `replay_attempts` | `id`, `finding_id`, environment fingerprint, outcome, predicate result | Isolation/reproducibility evidence |
| `reproduction_steps` | `id`, `finding_id`, ordinal, action payload, retained | Minimized ordered path |
| `artifacts` | `id`, `run_id`, `finding_id`, type, URI, SHA-256, byte_size, redaction_status | Artifact references and integrity |
| `trace_events` | `id`, `run_id`, sequence, event_type, timestamp, correlation_id, payload | Append-only execution audit |
| `review_decisions` | `id`, `finding_id`, reviewer, decision, rationale, created_at | Human triage history |
| `evaluation_runs` | `id`, dataset version, agent version, metrics JSON, status | Offline evaluation record |

Required constraints/indexes: a unique active job lease key as appropriate; `jobs(status, available_at)` partial index for ready jobs; `exploration_states(run_id, fingerprint)` unique; `actions(run_id, ordinal)` unique; `findings(run_id, signature)` unique; `trace_events(run_id, sequence)` unique; and foreign keys scoped through project/target ownership.

### Queue algorithm

1. Enqueue jobs transactionally with run creation or state discovery.
2. Worker atomically selects one `queued`/due-retry job using `FOR UPDATE SKIP LOCKED`, marks it `leased`, assigns owner and expiry, then commits.
3. Worker heartbeats before expiry. Completion, failure, and cancellation transitions require matching `lease_owner`.
4. A recovery loop returns expired leases to `queued` with backoff, or marks terminal failure after `max_attempts`.
5. Cancellation marks the run; workers check before every action and safely stop, then close contexts.

## 6. API contracts

All endpoints are `/api/v1`, authenticated, project-scoped, and use idempotency keys for create/start operations. Error body: `{ "error": { "code", "message", "correlation_id", "details" } }`.

| Method/path | Request / response contract | Notes |
| --- | --- | --- |
| `POST /projects/{project_id}/targets` | Target URL, policy; returns target ID/version | Validates authorization boundary and policy schema |
| `GET /targets/{target_id}` | Returns target and effective policy summary | Secret values omitted |
| `POST /targets/{target_id}/runs` | Optional named budget override within policy; returns `202 {run_id,status}` | Creates immutable policy snapshot and root job |
| `GET /runs/{run_id}` | Run status, budget use, counters, terminal reason | Polling MVP; streaming is future work |
| `POST /runs/{run_id}/cancel` | Returns accepted status | Cooperative cancellation |
| `GET /runs/{run_id}/trace` | Paginated redacted trace events | Supports audit/debugging |
| `GET /runs/{run_id}/findings` | Paginated finding summaries | Filters by status/confidence |
| `GET /findings/{finding_id}` | Finding, replay, reproduction, artifacts metadata | Artifact access uses authorized signed/read route |
| `POST /findings/{finding_id}/review` | `accepted|rejected|duplicate|inconclusive`, rationale; returns decision | Optimistic version check prevents conflicting review |
| `GET /findings/{finding_id}/export` | Returns JSON/Markdown report package | Manual export only |
| `POST /evaluations` | Dataset/version and run configuration; returns evaluation ID | Restricted admin/operator endpoint |

## 7. Deterministic judgment, replay, and minimization

The judgment engine defines versioned predicates, including: uncaught page exception; configured console error fingerprint; same-origin 5xx/failed critical request; navigation to unexpected error route; stable broken-link condition; or explicit workflow invariant breach. Each predicate must specify its observation inputs, normalization, matching threshold, and exclusion rules.

Candidate signatures combine predicate ID, normalized route, normalized action target, and normalized error/request fingerprint. A candidate is **validated** only if its predicate is observed again in a fresh browser context/session under equivalent target policy and input. Otherwise it is **inconclusive**. LLM explanations may enrich reports but cannot change a predicate result or status.

After validation, delta debugging uses deletion-based minimization of the action sequence. It tests candidate subsequences in fresh contexts; a shorter sequence is retained only if the same deterministic predicate recurs. It stops at configured replay/time budgets and reports whether minimization completed.

## 8. Sequence diagrams

### Exploration

```mermaid
sequenceDiagram
  participant User
  participant API as FastAPI/Control Plane
  participant DB as PostgreSQL
  participant W as Worker
  participant L as LLM Planner
  participant B as Playwright Sandbox
  User->>API: start run
  API->>DB: persist run, policy snapshot, root job
  API-->>User: 202 run_id
  W->>DB: atomically claim leased job
  W->>B: create fresh Chromium context
  B-->>W: normalized page state/events
  W->>L: sanitized state summary
  L-->>W: proposed actions
  W->>W: deterministic safety filter
  W->>B: execute approved action sequentially
  B-->>W: observations + artifact handles
  W->>DB: trace, state, action, observations
  W->>DB: heartbeat/complete or enqueue next work
```

### Validation and report

```mermaid
sequenceDiagram
  participant W as Worker
  participant J as Judgment Engine
  participant DB as PostgreSQL
  participant R as Replay Sandbox
  participant T as Triage
  W->>J: normalized observations
  J-->>W: candidate signature + predicate
  W->>DB: persist candidate and replay job
  W->>R: replay in fresh context/session
  R-->>W: predicate outcome + evidence
  alt recurs
    W->>R: delta-debug sequence
    W->>T: create validated report
  else does not recur
    W->>T: mark inconclusive
  end
  T->>DB: persist report and artifacts
```

## 9. Error handling and recovery

| Failure | Handling |
| --- | --- |
| Invalid API request/policy | Reject with 4xx field errors; create no run/job. |
| Worker crash/host loss | Lease expires; recovery requeues with bounded exponential backoff. |
| Browser crash/action timeout | Capture available evidence, close context, retry job if safe and attempts remain; otherwise record partial failure. |
| LLM timeout/invalid schema | Record planner failure; retry within planner budget or use deterministic fallback action ranking; never execute malformed output. |
| Database outage | Worker stops claiming new jobs; in-flight execution aborts safely if it cannot persist trace/lease. API returns retriable 503 where appropriate. |
| Artifact write failure | Do not classify a finding validated without required evidence; mark artifact failure and retry/mark incomplete. |
| Policy/cancellation change | Check before every action; terminate page/context safely; persist terminal/cancelled status. |
| Replay non-recurrence | Preserve evidence and mark finding inconclusive, never silently discard. |

Every error is structured with `error_code`, causal category, correlation/run/job IDs, retryability, attempt count, and sanitized diagnostic details. No raw secrets, cookies, authorization headers, or configured PII fields may be written to logs or artifacts.

## 10. Security boundaries

| Boundary | Controls |
| --- | --- |
| User to API | Authenticated project-scoped RBAC; request validation; audit events; rate limits. |
| API to database | Least-privilege service identity; parameterized access; tenant/project authorization in queries. |
| Worker to target app | Explicit allowlisted origins/routes; per-target rate/action budgets; egress policy; no general network access. |
| Worker/browser | Sandboxed container, non-root user, read-only image where practical, resource limits, disposable context, no host mounts except constrained artifact path. |
| Secret access | Secret references in PostgreSQL; runtime retrieval through approved secret provider; inject only into active worker; redact before persistence. |
| Artifact access | Project-scoped authorization, checksum, encryption at rest where platform supports it, retention/deletion policy, redacted metadata. |
| LLM boundary | Send only sanitized state/action summaries; exclude credentials, cookies, form values, and sensitive artifacts; schema validation and output limits. |

## 11. Technology decisions and trade-offs

| Decision | Why now | Trade-off / upgrade path |
| --- | --- | --- |
| Python 3.12 + FastAPI | Matches repository and strong async/data-validation ecosystem | API and control plane remain one deployable until scale requires separation |
| AsyncIO + `TaskGroup` | Efficient I/O orchestration and structured cancellation | CPU-heavy work must move to bounded processes later |
| PostgreSQL queue | Minimizes MVP infrastructure and gives transactional state/claiming | Lower throughput than dedicated broker; retain `JobQueue` interface for Redis later |
| Async Playwright + Chromium | Deterministic, supported browser automation with isolated contexts | Cross-browser coverage deferred |
| Local persistent artifact store | Lowest operational footprint | `ArtifactStore` maps later to S3 without changing domain records |
| Rules-based judgment | Auditable and reproducible bug validation | Lower semantic coverage than model-only judgment; rules expand via evaluation |
| External LLM planner | Improves exploratory breadth without making it authoritative | Cost/availability managed by budgets, timeout, fallback, and sanitization |
| Modular monolith | One codebase and simple delivery, separate worker scaling | Clear ports/interfaces prevent a future service split from becoming a rewrite |

## 12. Evaluation framework

Evaluation uses versioned, authorized fixture applications with seeded, labeled reachable defects and known non-defects. Each evaluation run records target/build, policy, agent code version, planner/judgment versions, timing, costs, and artifact completeness.

Metrics: reachable-defect recall (MVP target ≥80% on agreed suite), precision/false-positive rate, isolated replay rate, minimized-reproduction success rate, evidence-completeness rate, median runtime, action count, browser failure rate, and human review time. Findings are matched by normalized predicate/signature and human adjudication. Promotion requires comparison to a fixed baseline and no regression on safety-policy violations.
