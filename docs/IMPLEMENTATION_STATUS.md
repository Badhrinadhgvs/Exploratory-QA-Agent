# Implementation status

## Current stage

Phase 2 is in progress. The repository now has a tested control-plane foundation, artifact boundary, deterministic safety filter, and Playwright session adapter; no end-to-end browser target has yet been executed.

## Completed

- Inspected all product and architecture source documents before implementation.
- Added environment-based configuration and a local-only SQLite fallback.
- Added SQLAlchemy persistence entities for projects, targets, runs, jobs, findings, and review decisions. Secret values are not persisted; only a `test_account_secret_ref` may appear in a policy snapshot.
- Added the initial Alembic migration (`0001_initial`).
- Added FastAPI endpoints for health, project/target creation, target retrieval with secret references removed, run creation/listing/status/cancellation, finding retrieval/listing, and optimistic-concurrency review decisions.
- Added a database-backed queue with enqueue, PostgreSQL-compatible lease claiming, heartbeat, completion, failure/retry, expired-lease recovery with backoff, and run cancellation.
- Added a bounded separate worker CLI. It claims one job, recovers expired leases, records a handler failure safely, and never reports unknown work as success. Browser handlers are intentionally deferred to Phase 2.
- Added unit/API tests covering run creation/cancellation, review version conflicts, exclusive claim behavior, lease recovery, and worker retry behavior.
- Added local setup documentation and dependency definitions.
- Added checksum-backed local artifact storage with strict root containment.
- Added append-only artifact metadata and trace-event persistence schema in migration `0002_artifacts_trace`.
- Added a deterministic deny-by-default action safety filter: only a small UI action set is allowed, and navigation enforces domain/route policy before Playwright is invoked.
- Added an async Playwright Chromium session adapter with one disposable context per task, downloads disabled, outbound-domain routing guard, console/page-error/HTTP-error observation, and screenshots after approved actions.
- Wired the `explore` job to a safe root-navigation worker handler. It checks cancellation, persists normalized observations as sequential trace events, stores screenshots with checksums, and records terminal run state. The browser is injectable, so this persistence behavior is unit tested without a browser binary.

## Verified commands and results

Executed on 2026-12-03:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# Result: 8 passed

.\.venv\Scripts\alembic.exe upgrade head
# Result: migrations 0001_initial and 0002_artifacts_trace applied successfully using SQLite
```

`pytest` emits non-failing warnings from the installed FastAPI TestClient compatibility layer and because the managed workspace denies creation of pytest cache files.

The Playwright Python package was installed successfully. Chromium binary installation was initiated but did not complete in this managed environment; `playwright install --list` reported no installed browsers. Browser adapter unit coverage therefore validates the critical pre-browser safety path only.

## Architectural resolutions

- **PostgreSQL vs local execution:** PostgreSQL remains authoritative in production, as required by the architecture. A SQLite compatibility path is used only to make unit/API tests runnable without external infrastructure. Its locking behavior is not relied upon as equivalent to PostgreSQL.
- **Authentication/RBAC:** the product documents require it, but do not specify an identity provider, protocol, or role model. Endpoints therefore retain project ownership fields but do not claim authentication is implemented. This must be resolved before any shared deployment.
- **Artifact API:** the user request asks for artifact retrieval, but the existing architecture requires project-scoped authorized access and artifact checksums. That cannot be safely exposed until the artifact data model/storage adapter and authorization mechanism are implemented.

## Pending components

- Finish Phase 1: trace/event records, authorization/RBAC decision, and a PostgreSQL integration test proving concurrent claims. Worker lifecycle and reliable retry transitions are now implemented at the single-iteration level.
- Phase 2: bounded multi-action exploration, live-browser integration tests, and cancellation checks around every browser action.
- Phase 3: action-policy safety gate, sanitized state model, planner abstraction and deterministic fallback.
- Phase 4: deterministic predicates, findings candidate creation, replay and minimization.
- Phase 5: artifact access, reports/exports, read models, observability.
- Phase 6: evaluation fixtures/scoring, fault-injection/security/performance tests.

## Files introduced or materially changed

- `pyproject.toml`, `uv.lock`, `.env.example`, `README.md`
- `src/exploratory_qa_agent/{config,db,domain,models,schemas,queue,api,main,artifacts,safety,browser,exploration,worker}.py`
- `alembic.ini`, `alembic/env.py`, `alembic/versions/{0001_initial,0002_artifacts_and_trace_events}.py`
- `tests/test_control_plane.py`, `tests/test_queue.py`, `tests/test_safety_and_artifacts.py`, `tests/test_browser_contract.py`, `tests/test_exploration.py`

## Exact next task

Implement Phase 3 planner contracts and a deterministic fallback planner that discovers only anchors/forms from sanitized page state. Expand `ExploreHandler` into a bounded sequential loop that applies `SafetyFilter` before every action and persists skipped actions. Add a controlled local HTTP fixture plus a real Chromium integration test after `playwright install chromium` succeeds. Add a PostgreSQL integration test when a PostgreSQL URL is supplied.

## Resume commands

```powershell
uv sync --group dev
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\alembic.exe upgrade head
```
