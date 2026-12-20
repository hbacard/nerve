"""Agents used by the tests to check how NERVE_AGENT is loaded."""

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

agent = Agent(TestModel(custom_output_text="from the custom agent"))


def make_agent() -> Agent[None, str]:
    return Agent(TestModel(custom_output_text="from the factory"))


not_an_agent = 42
