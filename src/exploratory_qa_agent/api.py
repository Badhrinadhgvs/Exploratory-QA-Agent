"""FastAPI control plane. It never performs browser work in request handlers."""

from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from exploratory_qa_agent.config import settings
from exploratory_qa_agent.db import Base, engine, get_session
from exploratory_qa_agent.domain import FindingStatus, RunStatus
from exploratory_qa_agent.models import Finding, Project, Review, Run, Target
from exploratory_qa_agent.queue import JobQueue
from exploratory_qa_agent.schemas import FindingRead, ProjectCreate, ReviewCreate, RunCreate, RunRead, TargetCreate

queue = JobQueue(settings.lease_seconds, settings.max_job_attempts)


def not_found(resource: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": f"{resource} was not found"})


def create_app() -> FastAPI:
    app = FastAPI(title=settings.api_title, version="0.1.0")

    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"

    @app.get("/", include_in_schema=False)
    def frontend() -> RedirectResponse:
        """Open the integrated browser workspace."""
        return RedirectResponse(url="/frontend/")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/v1/projects", status_code=status.HTTP_201_CREATED)
    def create_project(payload: ProjectCreate, session: Session = Depends(get_session)) -> dict:
        if session.scalar(select(Project).where(Project.name == payload.name)):
            raise HTTPException(status_code=409, detail={"code": "project_exists", "message": "Project name already exists"})
        project = Project(**payload.model_dump())
        session.add(project)
        session.commit()
        return {"id": project.id, "name": project.name}

    @app.get("/api/v1/projects")
    def list_projects(session: Session = Depends(get_session)) -> list[dict]:
        return [
            {"id": project.id, "name": project.name, "owner_id": project.owner_id}
            for project in session.scalars(select(Project).order_by(Project.name))
        ]

    @app.post("/api/v1/projects/{project_id}/targets", status_code=status.HTTP_201_CREATED)
    def create_target(project_id: str, payload: TargetCreate, session: Session = Depends(get_session)) -> dict:
        if not session.get(Project, project_id):
            raise not_found("project")
        if payload.base_url.split("//", 1)[1].split("/", 1)[0] not in payload.policy.allowed_domains:
            raise HTTPException(status_code=422, detail={"code": "policy_boundary", "message": "base_url host must be allowed"})
        target = Target(project_id=project_id, name=payload.name, base_url=payload.base_url, policy=payload.policy.model_dump())
        session.add(target)
        session.commit()
        return {"id": target.id, "base_url": target.base_url, "status": target.status}

    @app.get("/api/v1/targets/{target_id}")
    def get_target(target_id: str, session: Session = Depends(get_session)) -> dict:
        target = session.get(Target, target_id)
        if not target:
            raise not_found("target")
        policy = dict(target.policy)
        policy.pop("test_account_secret_ref", None)
        return {"id": target.id, "project_id": target.project_id, "name": target.name, "base_url": target.base_url, "policy": policy}

    @app.get("/api/v1/targets")
    def list_targets(session: Session = Depends(get_session)) -> list[dict]:
        """Return safe target summaries for the browser workspace."""
        targets = session.scalars(select(Target).order_by(Target.name))
        result = []
        for target in targets:
            policy = dict(target.policy)
            policy.pop("test_account_secret_ref", None)
            result.append({
                "id": target.id,
                "project_id": target.project_id,
                "name": target.name,
                "base_url": target.base_url,
                "status": target.status,
                "policy": policy,
            })
        return result

    @app.post("/api/v1/targets/{target_id}/runs", status_code=status.HTTP_202_ACCEPTED, response_model=RunRead)
    def start_run(target_id: str, payload: RunCreate, session: Session = Depends(get_session)) -> Run:
        target = session.get(Target, target_id)
        if not target or target.status != "active":
            raise not_found("active target")
        policy = target.policy
        budget = (payload.budget.model_dump() if payload.budget else policy["budget"])
        # Caller can tighten policy budget but cannot expand it.
        for name in ("max_actions", "max_depth", "max_seconds"):
            if budget[name] > policy["budget"][name]:
                raise HTTPException(status_code=422, detail={"code": "budget_exceeds_policy", "message": f"{name} exceeds policy"})
        run = Run(target_id=target.id, status=RunStatus.QUEUED, policy_snapshot=policy, budget=budget)
        session.add(run)
        session.flush()
        queue.enqueue(session, run.id, "explore", {"start_url": target.base_url})
        session.commit()
        session.refresh(run)
        return run

    @app.get("/api/v1/runs", response_model=list[RunRead])
    def list_runs(session: Session = Depends(get_session)) -> list[Run]:
        return list(session.scalars(select(Run).order_by(Run.created_at.desc())))

    @app.get("/api/v1/runs/{run_id}", response_model=RunRead)
    def get_run(run_id: str, session: Session = Depends(get_session)) -> Run:
        run = session.get(Run, run_id)
        if not run:
            raise not_found("run")
        return run

    @app.post("/api/v1/runs/{run_id}/cancel", status_code=status.HTTP_202_ACCEPTED)
    def cancel_run(run_id: str, session: Session = Depends(get_session)) -> dict:
        run = session.get(Run, run_id)
        if not run:
            raise not_found("run")
        if run.status in {RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED}:
            return {"id": run.id, "status": run.status}
        run.cancel_requested_at = datetime.now(UTC)
        run.status = RunStatus.CANCELLING
        queue.cancel_run_jobs(session, run.id)
        session.commit()
        return {"id": run.id, "status": run.status}

    @app.get("/api/v1/runs/{run_id}/findings", response_model=list[FindingRead])
    def list_findings(run_id: str, session: Session = Depends(get_session)) -> list[Finding]:
        if not session.get(Run, run_id):
            raise not_found("run")
        return list(session.scalars(select(Finding).where(Finding.run_id == run_id)))

    @app.get("/api/v1/findings/{finding_id}", response_model=FindingRead)
    def get_finding(finding_id: str, session: Session = Depends(get_session)) -> Finding:
        finding = session.get(Finding, finding_id)
        if not finding:
            raise not_found("finding")
        return finding

    @app.post("/api/v1/findings/{finding_id}/review", status_code=status.HTTP_201_CREATED)
    def review_finding(finding_id: str, payload: ReviewCreate, session: Session = Depends(get_session)) -> dict:
        finding = session.get(Finding, finding_id)
        if not finding:
            raise not_found("finding")
        if finding.version != payload.expected_version:
            raise HTTPException(status_code=409, detail={"code": "version_conflict", "message": "Finding changed; reload before review"})
        finding.status = FindingStatus(payload.decision.value) if payload.decision.value != "accepted" else FindingStatus.VALIDATED
        finding.version += 1
        review = Review(finding_id=finding.id, reviewer=payload.reviewer, decision=payload.decision.value, rationale=payload.rationale)
        session.add(review)
        session.commit()
        return {"id": review.id, "finding_id": finding.id, "status": finding.status, "version": finding.version}

    app.mount("/frontend", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    return app


app = create_app()
