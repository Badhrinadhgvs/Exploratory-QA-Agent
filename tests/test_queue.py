from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from exploratory_qa_agent.db import Base
from exploratory_qa_agent.models import Project, Run, Target
from exploratory_qa_agent.queue import JobQueue, utcnow
from exploratory_qa_agent.worker import Worker


def test_claim_is_exclusive_and_expired_lease_recovers() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(engine, expire_on_commit=False)()
    project = Project(name="p", owner_id="o")
    target = Target(project=project, name="t", base_url="https://t.test", policy={})
    run = Run(target=target, policy_snapshot={}, budget={})
    session.add(run)
    session.flush()
    queue = JobQueue(lease_seconds=10, default_max_attempts=2)
    job = queue.enqueue(session, run.id, "explore")
    session.commit()
    claimed = queue.claim(session, "one")
    assert claimed and claimed.id == job.id
    assert queue.claim(session, "two") is None
    claimed.lease_expires_at = utcnow() - timedelta(seconds=1)
    assert queue.recover_expired(session) == 1
    # Recovery applies a bounded retry backoff; make the job due for this unit test.
    claimed.available_at = utcnow()
    session.commit()
    assert queue.claim(session, "two").id == job.id


def test_worker_retries_unknown_job_without_reporting_success() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(engine, expire_on_commit=False)()
    project = Project(name="p2", owner_id="o")
    run = Run(target=Target(project=project, name="t2", base_url="https://t.test", policy={}), policy_snapshot={}, budget={})
    session.add(run)
    session.flush()
    queue = JobQueue(lease_seconds=10, default_max_attempts=2)
    job = queue.enqueue(session, run.id, "not-implemented")
    session.commit()
    assert Worker("worker", {}).process_one(session)
    session.refresh(job)
    assert job.status == "queued"
    assert "no registered handler" in job.last_error
