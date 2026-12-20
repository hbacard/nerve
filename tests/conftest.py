import json
import os
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

# Before importing nerve: tests ignore your .env and never touch ./data
# (the module-level app opens the database).
os.environ["NERVE_ENV_FILE"] = ""
os.environ["NERVE_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="nerve-tests-")) / "nerve.db")

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import AgentInfo, DeltaThinkingCalls, DeltaThinkingPart, FunctionModel

from nerve.app import create_app
from nerve.config import Settings
from nerve.store import SqliteConversationStore


def chat_body(text: str = "Hello", chat_id: str = "chat-1", message_id: str = "m1", **extra) -> dict:
    """A request body as the UI (AI SDK useChat) sends it: the chat id and the new user message."""
    return {
        "trigger": "submit-message",
        "id": chat_id,
        "messages": [{"id": message_id, "role": "user", "parts": [{"type": "text", "text": text}]}],
        **extra,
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
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def store(tmp_path) -> SqliteConversationStore:
    return SqliteConversationStore(tmp_path / "nerve.db")


@pytest.fixture
def client(store) -> TestClient:
    agent = Agent(FunctionModel(stream_function=thinking_then_answer))
    return TestClient(create_app(agent, store=store, settings=Settings()))


@pytest.fixture
def lab_client(store) -> TestClient:
    """An app where a reverse proxy names the user in X-Nerve-User, as in lab mode."""
    agent = Agent(FunctionModel(stream_function=thinking_then_answer))
    settings = Settings(nerve_user_header="X-Nerve-User")
    return TestClient(create_app(agent, store=store, settings=settings))
