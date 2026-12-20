"""Settings, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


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

    @classmethod
    def from_env(cls) -> Settings:
        defaults = cls()
        return cls(
            model_name=os.getenv("MODEL_NAME", defaults.model_name),
            base_url=os.getenv("BASE_URL", defaults.base_url),
            api_key=os.getenv("API_KEY", defaults.api_key),
            nerve_agent=os.getenv("NERVE_AGENT") or None,
        )
