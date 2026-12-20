import json
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import AgentInfo, DeltaThinkingCalls, DeltaThinkingPart, FunctionModel

from nerve.app import create_app


def chat_body(text: str = "Hello") -> dict:
    """A request body as the UI (AI SDK useChat) sends it."""
    return {
        "trigger": "submit-message",
        "id": "chat-1",
        "messages": [{"id": "m1", "role": "user", "parts": [{"type": "text", "text": text}]}],
    }


def sse_events(body: str) -> list[dict]:
    """Decode the `data: {...}` lines of a streamed response."""
    events = []
    for line in body.splitlines():
        if line.startswith("data: ") and line != "data: [DONE]":
            events.append(json.loads(line.removeprefix("data: ")))
    return events


async def thinking_then_answer(
    _: list[ModelMessage], __: AgentInfo
) -> AsyncIterator[str | DeltaThinkingCalls]:
    """A fake model that reasons first, then answers in two pieces."""
    yield {0: DeltaThinkingPart(content="The user says hello.")}
    yield "Hello "
    yield "there!"


@pytest.fixture
def client() -> TestClient:
    agent = Agent(FunctionModel(stream_function=thinking_then_answer))
    return TestClient(create_app(agent))
