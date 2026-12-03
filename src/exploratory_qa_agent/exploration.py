"""Phase-2 worker handler for one authorized starting-page observation."""

import asyncio
from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from exploratory_qa_agent.artifacts import LocalArtifactStore
from exploratory_qa_agent.browser import BrowserSession, Observation
from exploratory_qa_agent.models import Artifact, Job, Run, TraceEvent
from exploratory_qa_agent.safety import Action
from exploratory_qa_agent.schemas import Policy


class ExploreHandler:
    """Executes only the root navigation; planning/frontier expansion comes in Phase 3."""

    def __init__(self, artifacts: LocalArtifactStore, browser_factory: Callable[[Policy], BrowserSession] = BrowserSession) -> None:
        self.artifacts = artifacts
        self.browser_factory = browser_factory

    def __call__(self, session: Session, job: Job) -> None:
        run = session.get(Run, job.run_id)
        if run is None:
            return
        if run.cancel_requested_at is not None:
            run.status = "cancelled"
            run.terminal_reason = "cancelled before browser navigation"
            return
        policy = Policy.model_validate(run.policy_snapshot)
        start_url = job.payload["start_url"]
        result = asyncio.run(self._navigate(policy, start_url))
        for observation in result.observations:
            self._trace(session, run.id, observation)
        if result.screenshot:
            saved = self.artifacts.put(run.id, "screenshot", result.screenshot, ".png")
            session.add(Artifact(run_id=run.id, kind="screenshot", uri=saved.uri, sha256=saved.sha256, byte_size=saved.byte_size, redaction_status="not_applicable"))
        run.status = "completed"
        run.terminal_reason = "root exploration completed; planner expansion pending"

    async def _navigate(self, policy: Policy, start_url: str):
        async with self.browser_factory(policy) as browser:
            return await browser.execute(Action("navigate", start_url))

    def _trace(self, session: Session, run_id: str, observation: Observation) -> None:
        previous = session.scalar(select(func.max(TraceEvent.sequence)).where(TraceEvent.run_id == run_id)) or 0
        session.add(TraceEvent(run_id=run_id, sequence=previous + 1, event_type=observation.event_type, correlation_id=run_id, payload=observation.payload))
