"""Durable database queue with explicit leases and recovery.

PostgreSQL deployments use row-level locking; SQLite support exists solely for local tests.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from exploratory_qa_agent.domain import JobStatus, RunStatus
from exploratory_qa_agent.models import Job, Run


def utcnow() -> datetime:
    return datetime.now(UTC)


class JobQueue:
    def __init__(self, lease_seconds: int, default_max_attempts: int) -> None:
        self.lease_seconds = lease_seconds
        self.default_max_attempts = default_max_attempts

    def enqueue(self, session: Session, run_id: str, kind: str, payload: dict | None = None) -> Job:
        job = Job(run_id=run_id, kind=kind, payload=payload or {}, max_attempts=self.default_max_attempts)
        session.add(job)
        return job

    def claim(self, session: Session, worker_id: str) -> Job | None:
        now = utcnow()
        statement = (
            select(Job)
            .join(Run)
            .where(Job.status == JobStatus.QUEUED, Job.available_at <= now, Run.cancel_requested_at.is_(None))
            .order_by(Job.available_at, Job.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        job = session.scalar(statement)
        if job is None:
            return None
        job.status = JobStatus.LEASED
        job.lease_owner = worker_id
        job.lease_expires_at = now + timedelta(seconds=self.lease_seconds)
        job.attempt += 1
        if job.run.status == RunStatus.QUEUED:
            job.run.status = RunStatus.RUNNING
        return job

    def heartbeat(self, session: Session, job_id: str, worker_id: str) -> bool:
        changed = session.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == JobStatus.LEASED, Job.lease_owner == worker_id)
            .values(lease_expires_at=utcnow() + timedelta(seconds=self.lease_seconds))
        ).rowcount
        return changed == 1

    def complete(self, session: Session, job_id: str, worker_id: str) -> bool:
        changed = session.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == JobStatus.LEASED, Job.lease_owner == worker_id)
            .values(status=JobStatus.COMPLETED, lease_owner=None, lease_expires_at=None)
        ).rowcount
        return changed == 1

    def fail(self, session: Session, job_id: str, worker_id: str, error: str) -> bool:
        """Release a leased job for retry or mark it terminal after its last attempt."""
        job = session.scalar(
            select(Job).where(Job.id == job_id, Job.status == JobStatus.LEASED, Job.lease_owner == worker_id).with_for_update()
        )
        if job is None:
            return False
        job.last_error = error[:4000]
        job.lease_owner = None
        job.lease_expires_at = None
        if job.attempt >= job.max_attempts:
            job.status = JobStatus.FAILED
            job.run.status = RunStatus.FAILED
            job.run.terminal_reason = "job exhausted retry limit"
        else:
            job.status = JobStatus.QUEUED
            job.available_at = utcnow() + timedelta(seconds=min(2**job.attempt, 60))
        return True

    def recover_expired(self, session: Session) -> int:
        now = utcnow()
        expired = session.scalars(select(Job).where(Job.status == JobStatus.LEASED, Job.lease_expires_at < now)).all()
        for job in expired:
            job.lease_owner = None
            job.lease_expires_at = None
            if job.attempt >= job.max_attempts:
                job.status = JobStatus.FAILED
                job.last_error = "lease expired after maximum attempts"
            else:
                job.status = JobStatus.QUEUED
                job.available_at = now + timedelta(seconds=min(2**job.attempt, 60))
        return len(expired)

    def cancel_run_jobs(self, session: Session, run_id: str) -> int:
        return session.execute(
            update(Job)
            .where(Job.run_id == run_id, Job.status.in_([JobStatus.QUEUED, JobStatus.LEASED]))
            .values(status=JobStatus.CANCELLED, lease_owner=None, lease_expires_at=None)
        ).rowcount
