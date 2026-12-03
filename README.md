# Exploratory QA Agent

An evidence-driven exploratory testing service for explicitly authorized web applications. The current implementation provides a control plane, database queue, root-page Playwright execution adapter, trace metadata, and local artifacts. Planning, LLM integration, finding judgment/replay, reports, and evaluation are not implemented.

## Quick start (current local SQLite mode)

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync --group dev
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\exploratory-qa-agent.exe
```

In a second PowerShell window, use `Invoke-RestMethod http://127.0.0.1:8000/health`. The API documentation is at `http://127.0.0.1:8000/docs`.

The worker is a one-job command, not a daemon:

```powershell
.\.venv\Scripts\exploratory-qa-worker.exe --id local-worker-1
```

Browser exploration additionally requires a local Chromium binary:

```powershell
.\.venv\Scripts\playwright.exe install chromium
```

For production, PostgreSQL is required for queue locking. The project currently does **not** declare a PostgreSQL driver (`psycopg`), so the shown PostgreSQL URL cannot run from a clean `uv sync` environment yet. Do not regard the current build as production-ready.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\alembic.exe upgrade head
```

See [the local development guide](docs/LOCAL_DEVELOPMENT_GUIDE.md) for verified Windows commands, limitations, and a first-run walkthrough. See [implementation status](docs/IMPLEMENTATION_STATUS.md) for the remaining product work.
