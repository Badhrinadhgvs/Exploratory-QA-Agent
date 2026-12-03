from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from exploratory_qa_agent.artifacts import LocalArtifactStore
from exploratory_qa_agent.browser import BrowserResult, Observation
from exploratory_qa_agent.db import Base
from exploratory_qa_agent.exploration import ExploreHandler
from exploratory_qa_agent.models import Artifact, Job, Project, Run, Target, TraceEvent


class FakeBrowser:
    def __init__(self, policy):
        self.policy = policy

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def execute(self, action):
        return BrowserResult("https://fixture.test/", [Observation("console", {"text": "ok"})], b"png")


def test_explore_handler_persists_trace_and_screenshot() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(engine, expire_on_commit=False)()
    run = Run(target=Target(project=Project(name="explore", owner_id="qa"), name="target", base_url="https://fixture.test", policy={"allowed_domains": ["fixture.test"]}), policy_snapshot={"allowed_domains": ["fixture.test"]}, budget={})
    session.add(run)
    session.flush()
    job = Job(run_id=run.id, kind="explore", payload={"start_url": "https://fixture.test"})
    ExploreHandler(LocalArtifactStore(Path(".test-artifacts")), FakeBrowser)(session, job)
    session.commit()
    assert session.scalar(select(TraceEvent).where(TraceEvent.run_id == run.id)).event_type == "console"
    assert session.scalar(select(Artifact).where(Artifact.run_id == run.id)).kind == "screenshot"
    assert run.status == "completed"
