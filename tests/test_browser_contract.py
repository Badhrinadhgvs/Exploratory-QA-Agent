import asyncio

from exploratory_qa_agent.browser import BrowserSession
from exploratory_qa_agent.safety import Action
from exploratory_qa_agent.schemas import Policy


def test_browser_session_skips_unsafe_action_before_browser_access() -> None:
    """A prohibited action is rejected deterministically; no Chromium install is needed."""
    session = BrowserSession(Policy(allowed_domains=["fixture.test"]))
    result = asyncio.run(session.execute(Action("click", "delete-account")))
    assert result.observations[0].event_type == "skipped_action"
    assert result.observations[0].payload["reason"] == "prohibited_action"
