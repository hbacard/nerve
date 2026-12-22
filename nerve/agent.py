"""The agent Nerve talks to: the built-in one, or your own Pydantic AI agent."""

from __future__ import annotations

import importlib

from pydantic_ai import Agent
from pydantic_ai.agent import AbstractAgent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from nerve.config import Settings

DEFAULT_INSTRUCTIONS = "You are a helpful assistant."


def model_from_settings(settings: Settings | None = None, model_name: str | None = None) -> OpenAIChatModel:
    """A model served by any OpenAI-compatible server (Ollama, vLLM, LiteLLM proxy...).

    Handy in your own agent module, to reuse `MODEL_NAME`, `BASE_URL` and `API_KEY`.
    `model_name` picks another model on the same server.
    """
    settings = settings or Settings.from_env()
    return OpenAIChatModel(
        model_name or settings.model_name,
        provider=OpenAIProvider(base_url=settings.base_url, api_key=settings.api_key.get_secret_value()),
    )


def default_agent(settings: Settings | None = None) -> Agent[None, str]:
    """The built-in agent: a plain assistant on the configured model."""
    return Agent(model_from_settings(settings), instructions=DEFAULT_INSTRUCTIONS)


def load_agent(spec: str) -> AbstractAgent:
    """Load an agent from `package.module:attribute`.

    The attribute can be a Pydantic AI agent, or a function with no arguments that returns one.
    """
    module_name, sep, attribute = spec.partition(":")
    if not sep or not module_name or not attribute:
        raise ValueError(f"NERVE_AGENT must look like 'package.module:attribute', got {spec!r}")

    module = importlib.import_module(module_name)
    try:
        obj = getattr(module, attribute)
    except AttributeError as e:
        raise ValueError(f"Module {module_name!r} has no attribute {attribute!r}") from e

    if not isinstance(obj, AbstractAgent) and callable(obj):
        obj = obj()
    if not isinstance(obj, AbstractAgent):
        raise TypeError(f"{spec!r} is not a Pydantic AI agent (got {type(obj).__name__})")
    return obj


def resolve_agent(settings: Settings) -> AbstractAgent:
    """Your agent if `NERVE_AGENT` is set, otherwise the built-in one."""
    if settings.nerve_agent:
        return load_agent(settings.nerve_agent)
    return default_agent(settings)
