from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from exploratory_qa_agent.api import app
from exploratory_qa_agent.db import Base, get_session
from exploratory_qa_agent.models import Finding


def make_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override
    return TestClient(app), factory


def test_create_target_start_and_cancel_run() -> None:
    client, factory = make_client()
    project = client.post("/api/v1/projects", json={"name": "demo", "owner_id": "qa"}).json()
    target = client.post(f"/api/v1/projects/{project['id']}/targets", json={
        "name": "fixture", "base_url": "https://fixture.test", "policy": {"allowed_domains": ["fixture.test"]}
    }).json()
    run = client.post(f"/api/v1/targets/{target['id']}/runs", json={}).json()
    assert run["status"] == "queued"
    assert client.get("/api/v1/runs").json()[0]["id"] == run["id"]
    assert client.get("/api/v1/projects").json()[0]["id"] == project["id"]
    assert client.get("/api/v1/targets").json()[0]["id"] == target["id"]
    assert client.get("/frontend/").status_code == 200
    cancelled = client.post(f"/api/v1/runs/{run['id']}/cancel").json()
    assert cancelled["status"] == "cancelling"
    app.dependency_overrides.clear()


def test_review_requires_current_version() -> None:
    client, factory = make_client()
    project = client.post("/api/v1/projects", json={"name": "review", "owner_id": "qa"}).json()
    target = client.post(f"/api/v1/projects/{project['id']}/targets", json={"name": "t", "base_url": "https://fixture.test", "policy": {"allowed_domains": ["fixture.test"]}}).json()
    run = client.post(f"/api/v1/targets/{target['id']}/runs", json={}).json()
    with factory.begin() as session:
        finding = Finding(run_id=run["id"], signature="s", predicate="page_exception", summary="boom")
        session.add(finding)
    response = client.post(f"/api/v1/findings/{finding.id}/review", json={"reviewer": "qa", "decision": "accepted", "expected_version": 1})
    assert response.status_code == 201
    assert response.json()["status"] == "validated"
    conflict = client.post(f"/api/v1/findings/{finding.id}/review", json={"reviewer": "qa", "decision": "rejected", "expected_version": 1})
    assert conflict.status_code == 409
    app.dependency_overrides.clear()
