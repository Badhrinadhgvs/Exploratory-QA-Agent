# Local Development and Execution Guide (Windows 11)

This guide is based on the repository as it exists today. It intentionally distinguishes the runnable control-plane/root-navigation slice from the planned MVP. The project is **not yet a complete exploratory QA agent**: it has no LLM provider, planner, multi-page exploration, bug judgment, replay, report export, artifact API, authentication, or evaluation framework.

## What currently runs

- FastAPI control plane on `127.0.0.1:8000`.
- SQLite local development database by default.
- Alembic migrations `0001_initial` and `0002_artifacts_trace`.
- One-shot worker command that claims at most one job, performs the target's configured root navigation, then exits.
- Local artifact bytes under `artifacts\` when a Playwright run succeeds; metadata is stored in the database.

The worker does not discover a site map, create findings, or generate a report. `GET /api/v1/runs/{run_id}/findings` will normally be an empty list.

## Prerequisites

Install these on Windows 11:

1. Python 3.12 or newer. The project requires `>=3.12`; its current `.python-version` is `3.12`.
2. [uv](https://docs.astral.sh/uv/), the project's dependency manager.
3. PowerShell.
4. For browser work, enough permission to run Playwright's bundled Node process and download Chromium.
5. PostgreSQL only for the intended production queue path; it is not needed for the tested local SQLite path.

Open PowerShell in the repository root:

```powershell
Set-Location 'D:\Exploratory QA Agent'
```

## Initial setup

Create/synchronize the virtual environment. `uv` creates it at `.venv\`.

```powershell
uv sync --group dev
```

To activate it for interactive commands:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the executable paths shown throughout this document instead; they do not require activation. Do not lower your execution policy merely for this project.

The project defines these dependency groups:

- Runtime: FastAPI, SQLAlchemy, Alembic, Pydantic, Uvicorn, Playwright.
- Development: pytest, pytest-cov, and httpx.

## Environment configuration

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

The complete set of implemented application settings is:

| Variable | Default | Purpose |
| --- | --- | --- |
| `EQA_DATABASE_URL` | `sqlite:///./exploratory_qa_agent.db` | SQLAlchemy database URL. |
| `EQA_ARTIFACT_ROOT` | `artifacts` | Local evidence directory. |
| `EQA_LEASE_SECONDS` | `60` | Job lease duration; accepted range 5–3600. |
| `EQA_MAX_JOB_ATTEMPTS` | `3` | Queue retry limit; accepted range 1–20. |

There are no implemented environment variables for an LLM, an API key, credentials, authentication, or an external artifact service. The `test_account_secret_ref` field is only stored as a reference in target policy; no secret provider or browser login flow exists.

## Database setup and migrations

### Recommended current local path: SQLite

Keep the default `EQA_DATABASE_URL` in `.env`, then initialize the schema:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
```

Expected current revision: `0002_artifacts_trace (head)`.

The SQLite database will be created as `exploratory_qa_agent.db` in the repository root.

### PostgreSQL: intended, but currently blocked from a clean install

The architecture requires PostgreSQL for real `FOR UPDATE SKIP LOCKED` queue semantics. A PostgreSQL URL is supported by configuration, for example:

```text
postgresql+psycopg://eqa:change-me@localhost:5432/exploratory_qa
```

However, `pyproject.toml` does not declare the required `psycopg` driver. Therefore, after a clean `uv sync`, running PostgreSQL migrations or the API with that URL will fail before connecting. This is a repository dependency defect, not a Windows setup step that can be truthfully completed without changing dependencies.

If you already maintain PostgreSQL locally, create the database/user using your normal PostgreSQL administration process, set `EQA_DATABASE_URL` in `.env`, and add the missing driver to the project's managed dependencies before using this mode. Do not use SQLite to validate multi-worker PostgreSQL queue behavior.

For reference only, a Docker Desktop PostgreSQL instance could be started with the following command; it does not remove the missing-driver block:

```powershell
docker run --name exploratory-qa-postgres --env POSTGRES_USER=eqa --env POSTGRES_PASSWORD=change-me --env POSTGRES_DB=exploratory_qa --publish 5432:5432 --detach postgres:16
```

## Playwright Chromium

Install the browser after dependencies are synchronized:

```powershell
.\.venv\Scripts\playwright.exe install chromium
.\.venv\Scripts\playwright.exe install --list
```

The second command should list Chromium. If it does not, the worker cannot perform real browser navigation. In the managed implementation environment, browser launch was not verified because Playwright could not start its bundled Node executable; that restriction may not apply to your Windows workstation.

## Start the API

In PowerShell window 1:

```powershell
Set-Location 'D:\Exploratory QA Agent'
.\.venv\Scripts\exploratory-qa-agent.exe
```

The entry point binds only to `127.0.0.1:8000`. Verify it from PowerShell window 2:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'
```

Expected response:

```text
status
------
ok
```

Open the generated OpenAPI UI in a browser at `http://127.0.0.1:8000/docs`.

## First authorized root-navigation run

Only use a web application you own or are explicitly authorized to test. Replace the placeholder host below with that target. The target must exactly appear in `allowed_domains`.

In PowerShell window 2:

```powershell
$project = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/projects' -ContentType 'application/json' -Body (@{ name = 'local-demo'; owner_id = 'local-user' } | ConvertTo-Json)

$targetBody = @{
  name = 'authorized-target'
  base_url = 'https://YOUR-AUTHORIZED-HOST.example'
  policy = @{
    allowed_domains = @('YOUR-AUTHORIZED-HOST.example')
    allowed_routes = @('/')
    denied_routes = @()
    prohibited_actions = @('delete', 'payment', 'download')
    budget = @{ max_actions = 25; max_depth = 5; max_seconds = 300 }
  }
} | ConvertTo-Json -Depth 5

$target = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/projects/$($project.id)/targets" -ContentType 'application/json' -Body $targetBody
$run = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/targets/$($target.id)/runs" -ContentType 'application/json' -Body '{}'
$run
```

The API returns a queued run and creates one `explore` job. It does not start a background worker automatically.

## Start the worker and monitor the run

In PowerShell window 3, run the one-shot worker:

```powershell
Set-Location 'D:\Exploratory QA Agent'
.\.venv\Scripts\exploratory-qa-worker.exe --id local-worker-1
```

This command exits after one claim attempt. It is not an asynchronous daemon. To process another queued job, invoke it again.

Monitor the run in window 2:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/runs/$($run.id)"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/runs/$($run.id)/findings"
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/runs'
```

Current behavior after a successful root navigation is `status: completed` with terminal reason `root exploration completed; planner expansion pending`. A browser, target, or artifact failure causes queue retry behavior; inspect the database for job error details because no job-read API exists.

## Findings, artifacts, reviews, and cancellation

Implemented read/review routes are:

- `GET /api/v1/runs/{run_id}/findings`
- `GET /api/v1/findings/{finding_id}`
- `POST /api/v1/findings/{finding_id}/review`
- `POST /api/v1/runs/{run_id}/cancel`

There is no finding detection implementation, artifact retrieval endpoint, report/export endpoint, trace endpoint, or dashboard. Artifact files, when generated, are stored below `artifacts\{run-id}\screenshot\`; they are not yet exposed through the API. No LLM provider can be configured, because no planner integration exists.

To request cancellation of an active run:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/runs/$($run.id)/cancel"
```

## Verification and troubleshooting

Run the locally available tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\alembic.exe upgrade head
```

Known outcomes and limitations:

- The current test suite covers unit/API behavior only; it does not run a real Chromium target, PostgreSQL queue, LLM planner, replay, or evaluation scenario.
- A FastAPI TestClient deprecation warning and a pytest cache permission warning can appear in the managed environment. The test result is the authoritative pass/fail signal.
- If `playwright install chromium` fails, retry from an elevated or unrestricted PowerShell only if that aligns with your organization’s policy; otherwise browser runs cannot work.
- If a worker exits with a Playwright launch error, confirm Chromium is listed by `playwright install --list` and that endpoint security software permits the bundled Playwright Node process.
- If API startup fails after setting a PostgreSQL URL, the missing `psycopg` dependency is the known cause described above.
- No LLM configuration is missing from your `.env`; it is absent from the implementation.

## Shutdown

- API: press `Ctrl+C` in the PowerShell window running `exploratory-qa-agent.exe`.
- Worker: it exits on its own after one iteration; press `Ctrl+C` only if it is still running.
- Docker PostgreSQL reference container: `docker stop exploratory-qa-postgres`. This stops the container but preserves its data unless you remove the container/volume separately.

## Exact current local command order

Use this SQLite sequence for the currently runnable implementation:

```powershell
Set-Location 'D:\Exploratory QA Agent'
uv sync --group dev
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\playwright.exe install chromium
.\.venv\Scripts\exploratory-qa-agent.exe
```

Then, in another PowerShell window:

```powershell
Set-Location 'D:\Exploratory QA Agent'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'
```

Follow the **First authorized root-navigation run** commands above, then execute `exploratory-qa-worker.exe --id local-worker-1` in a third window. This runs the implemented slice; it does not run the unimplemented full MVP workflow.
