"""API input/output contracts. Policies deliberately accept no credential values."""

from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from exploratory_qa_agent.domain import ReviewDecision


class Budget(BaseModel):
    max_actions: int = Field(default=25, ge=1, le=10_000)
    max_depth: int = Field(default=5, ge=0, le=100)
    max_seconds: int = Field(default=300, ge=5, le=86_400)


class Policy(BaseModel):
    allowed_domains: list[str] = Field(min_length=1)
    allowed_routes: list[str] = Field(default_factory=lambda: ["/"])
    denied_routes: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=lambda: ["delete", "payment", "download"])
    budget: Budget = Field(default_factory=Budget)
    test_account_secret_ref: str | None = None


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    owner_id: str = Field(min_length=1, max_length=200)


class TargetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    base_url: str
    policy: Policy

    @field_validator("base_url")
    @classmethod
    def valid_http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute http(s) URL")
        return value.rstrip("/")


class RunCreate(BaseModel):
    budget: Budget | None = None


class ReviewCreate(BaseModel):
    reviewer: str = Field(min_length=1, max_length=200)
    decision: ReviewDecision
    rationale: str | None = Field(default=None, max_length=5000)
    expected_version: int = Field(ge=1)


class RunRead(BaseModel):
    id: str
    target_id: str
    status: str
    budget: dict
    terminal_reason: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class FindingRead(BaseModel):
    id: str
    run_id: str
    signature: str
    status: str
    predicate: str
    summary: str
    evidence: dict
    version: int

    model_config = {"from_attributes": True}
