"""Settings, read from environment variables and from the project's `.env` file, and checked at startup."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Backend settings. Each field is read from the environment variable of the same name in capitals.

    Values come, from strongest to weakest: arguments passed to `Settings(...)`, real environment
    variables, the `.env` file (only with `Settings.from_env()`), then the defaults below. An empty
    variable (`NERVE_AGENT=`) counts as unset. A wrong value stops the backend at startup with a
    message naming the variable.
    """

    model_config = SettingsConfigDict(
        env_ignore_empty=True,
        extra="ignore",  # .env also holds settings for Docker Compose and Caddy
        frozen=True,
        protected_namespaces=(),  # allow a field called model_name
    )

    model_name: str = "llama3.2"
    """Model name on the OpenAI-compatible server (`MODEL_NAME`)."""

    base_url: str = "http://localhost:11434/v1"
    """Address of the OpenAI-compatible server: Ollama, vLLM, LiteLLM... (`BASE_URL`)."""

    api_key: SecretStr = SecretStr("not-needed")
    """Key for the model server, if it needs one (`API_KEY`). Hidden when the settings are printed."""

    nerve_agent: str | None = None
    """Your own agent, as `package.module:attribute` (`NERVE_AGENT`). Unset: use the built-in agent."""

    nerve_db_path: str = "data/nerve.db"
    """SQLite file where conversations are saved (`NERVE_DB_PATH`). Keep it out of git: it holds all chats."""

    nerve_user_header: str | None = None
    """Request header naming the signed-in user, set by a trusted reverse proxy (`NERVE_USER_HEADER`).

    Each user then only sees their own conversations. Unset: single-user mode, everything belongs to "local".
    Only set it when the backend is reachable through that proxy alone, as in `compose.lab.yaml`.
    """

    nerve_models: str | None = None
    """Comma-separated models people may pick in the UI (`NERVE_MODELS`), e.g. `qwen3:8b,llama3.2`.

    Unset: every model the server lists at `BASE_URL/models`. `MODEL_NAME` is always offered, as the default.
    """

    @property
    def allowed_models(self) -> list[str] | None:
        """`NERVE_MODELS` as a list, or `None` when unset."""
        if self.nerve_models is None:
            return None
        return [name.strip() for name in self.nerve_models.split(",") if name.strip()]

    @field_validator("base_url")
    @classmethod
    def _check_base_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://, e.g. http://localhost:11434/v1")
        return value.rstrip("/")

    @field_validator("nerve_agent")
    @classmethod
    def _check_agent(cls, value: str | None) -> str | None:
        if value is not None and value.count(":") != 1:
            raise ValueError("must look like package.module:attribute, e.g. agents.lab:agent")
        return value

    @classmethod
    def from_env(cls) -> Settings:
        """The settings from the environment and the `.env` file.

        The file is the project's `.env`, or the one `NERVE_ENV_FILE` names; an empty `NERVE_ENV_FILE`
        reads no file (the tests do this). In Docker the image has no `.env` (see `.dockerignore`):
        Compose passes the settings as environment variables instead.
        """
        env_file = os.getenv("NERVE_ENV_FILE", str(DEFAULT_ENV_FILE))
        return cls(_env_file=env_file or None)  # type: ignore[call-arg]
