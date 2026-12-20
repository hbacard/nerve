"""Settings, read from environment variables and from the project's `.env` file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file() -> None:
    """Load the `.env` file into the environment, so `uvicorn nerve.app:app` picks up its settings.

    Variables already set in the real environment win over the file. `NERVE_ENV_FILE` points at
    another file; set it to an empty value to load none (the tests do). In Docker the image has no
    `.env` (see `.dockerignore`): Compose passes the settings instead.
    """
    env_file = os.getenv("NERVE_ENV_FILE", str(PROJECT_ROOT / ".env"))
    if env_file:
        load_dotenv(env_file, override=False)


load_env_file()


@dataclass(frozen=True)
class Settings:
    """Backend settings. Every field has an environment variable of the same name in capitals."""

    model_name: str = "llama3.2"
    """Model name on the OpenAI-compatible server (`MODEL_NAME`)."""

    base_url: str = "http://localhost:11434/v1"
    """Address of the OpenAI-compatible server: Ollama, vLLM, LiteLLM... (`BASE_URL`)."""

    api_key: str = "not-needed"
    """Key for the model server, if it needs one (`API_KEY`)."""

    nerve_agent: str | None = None
    """Your own agent, as `package.module:attribute` (`NERVE_AGENT`). Empty: use the built-in agent."""

    nerve_db_path: str = "data/nerve.db"
    """SQLite file where conversations are saved (`NERVE_DB_PATH`). Keep it out of git: it holds all chats."""

    nerve_user_header: str | None = None
    """Request header naming the signed-in user, set by a trusted reverse proxy (`NERVE_USER_HEADER`).

    Each user then only sees their own conversations. Empty: single-user mode, everything belongs to "local".
    Only set it when the backend is reachable through that proxy alone, as in `compose.lab.yaml`.
    """

    @classmethod
    def from_env(cls) -> Settings:
        defaults = cls()
        return cls(
            model_name=os.getenv("MODEL_NAME", defaults.model_name),
            base_url=os.getenv("BASE_URL", defaults.base_url),
            api_key=os.getenv("API_KEY", defaults.api_key),
            nerve_agent=os.getenv("NERVE_AGENT") or None,
            nerve_db_path=os.getenv("NERVE_DB_PATH") or defaults.nerve_db_path,
            nerve_user_header=os.getenv("NERVE_USER_HEADER") or None,
        )
