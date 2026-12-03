"""Application configuration, loaded only from safe environment values."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="EQA_", extra="ignore")
    database_url: str = "sqlite:///./exploratory_qa_agent.db"
    artifact_root: Path = Path("artifacts")
    api_title: str = "Exploratory QA Agent"
    lease_seconds: int = Field(default=60, ge=5, le=3600)
    max_job_attempts: int = Field(default=3, ge=1, le=20)


settings = Settings()
