from pathlib import Path

import pytest

from exploratory_qa_agent.artifacts import LocalArtifactStore
from exploratory_qa_agent.safety import Action, SafetyFilter
from exploratory_qa_agent.schemas import Policy


def test_artifact_store_is_checksum_backed_and_cannot_escape_root() -> None:
    # The managed test environment denies writes under the OS temp directory.
    store = LocalArtifactStore(Path(".test-artifacts"))
    saved = store.put("run-1", "screenshot", b"evidence", ".png")
    assert saved.byte_size == 8
    assert len(saved.sha256) == 64
    assert store.read(saved.uri) == b"evidence"
    with pytest.raises(FileNotFoundError):
        store.read("../../secrets.txt")


def test_safety_filter_denies_unsafe_navigation_and_action() -> None:
    policy = Policy(allowed_domains=["fixture.test"], allowed_routes=["/app"], denied_routes=["/app/admin"])
    safety = SafetyFilter()
    assert safety.evaluate(policy, Action("navigate", "https://fixture.test/app/home")).allowed
    assert safety.evaluate(policy, Action("navigate", "https://evil.test/app")).reason == "unauthorized_domain"
    assert safety.evaluate(policy, Action("navigate", "https://fixture.test/app/admin")).reason == "denied_route"
    assert safety.evaluate(policy, Action("navigate", "https://fixture.test/other")).reason == "route_outside_allowlist"
    assert safety.evaluate(policy, Action("click", "delete-account")).reason == "prohibited_action"
