"""Separate, bounded worker process for leased jobs.

The explore handler is intentionally not registered yet: browser execution belongs to
Phase 2. Unknown job kinds fail safely and leave an audit trail for retry handling.
"""

import argparse
import logging
from collections.abc import Callable

from sqlalchemy.orm import Session

from exploratory_qa_agent.config import settings
from exploratory_qa_agent.db import SessionLocal
from exploratory_qa_agent.artifacts import LocalArtifactStore
from exploratory_qa_agent.exploration import ExploreHandler
from exploratory_qa_agent.models import Job
from exploratory_qa_agent.queue import JobQueue

logger = logging.getLogger(__name__)
Handler = Callable[[Session, Job], None]


class Worker:
    def __init__(self, worker_id: str, handlers: dict[str, Handler] | None = None) -> None:
        self.worker_id = worker_id
        self.handlers = handlers if handlers is not None else {"explore": ExploreHandler(LocalArtifactStore(settings.artifact_root))}
        self.queue = JobQueue(settings.lease_seconds, settings.max_job_attempts)

    def process_one(self, session: Session) -> bool:
        self.queue.recover_expired(session)
        job = self.queue.claim(session, self.worker_id)
        if job is None:
            session.commit()
            return False
        try:
            handler = self.handlers.get(job.kind)
            if handler is None:
                raise RuntimeError(f"no registered handler for job kind {job.kind!r}")
            handler(session, job)
            if not self.queue.complete(session, job.id, self.worker_id):
                raise RuntimeError("job lease was lost before completion")
            session.commit()
            logger.info("completed job %s", job.id)
        except Exception as exc:
            logger.exception("job %s failed", job.id)
            self.queue.fail(session, job.id, self.worker_id, str(exc))
            session.commit()
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one Exploratory QA Agent worker iteration")
    parser.add_argument("--id", default="local-worker")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as session:
        processed = Worker(args.id).process_one(session)
    raise SystemExit(0 if processed else 1)


if __name__ == "__main__":
    main()
