"""CLI entry point for local development."""

import uvicorn


def main() -> None:
    uvicorn.run("exploratory_qa_agent.api:app", host="127.0.0.1", port=8000, reload=False)
