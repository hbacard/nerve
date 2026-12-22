"""Regenerating an answer and editing a message, as the UI sends them.

The UI sends only the message it (re)submits, with its id. The server sees that the id belongs to a stored
user message, cuts the stored history just before it, runs again, and keeps the replaced turn as a branch.
"""

import itertools

import anyio
import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent
from pydantic_ai.models.function import AgentInfo, FunctionModel

from nerve.app import create_app
from nerve.config import Settings
from tests.conftest import sse_events


@pytest.fixture
def client(store) -> TestClient:
    """An agent whose answers are numbered, so a regenerated answer differs from the first one."""
    counter = itertools.count(1)

    async def numbered(_messages, _info: AgentInfo):
        yield f"answer {next(counter)}"

    return TestClient(
        create_app(Agent(FunctionModel(stream_function=numbered)), store=store, settings=Settings())
    )


def user_message(message_id: str, text: str) -> dict:
    return {"id": message_id, "role": "user", "parts": [{"type": "text", "text": text}]}


def submit(client, message_id, text, entry_id=None) -> str:
    """Send a user message; return the id of the last stored entry, for the next request."""
    body = {"trigger": "submit-message", "id": "c1", "messages": [user_message(message_id, text)]}
    if entry_id:
        body["pydanticAiEntryId"] = entry_id
    return last_entry_id(client.post("/chat", json=body))


def regenerate(client, message_id, text, entry_id, assistant_id) -> str:
    body = {
        "trigger": "regenerate-message",
        "id": "c1",
        "messageId": assistant_id,
        "messages": [user_message(message_id, text)],
        "pydanticAiEntryId": entry_id,
    }
    return last_entry_id(client.post("/chat", json=body))


def last_entry_id(response) -> str:
    saved = [e for e in sse_events(response.text) if e["type"] == "data-conversation-saved"]
    assert saved, f"turn not saved: {response.text[:300]}"
    return saved[-1]["data"]["entry_ids"][-1]


def texts(client) -> list[str]:
    detail = client.get("/conversations/c1").json()
    return [p["text"] for m in detail["messages"] for p in m["parts"] if p["type"] == "text"]


def assistant_ids(client) -> list[str]:
    return [m["id"] for m in client.get("/conversations/c1").json()["messages"] if m["role"] == "assistant"]


def test_regenerate_replaces_the_last_answer(client):
    entry = submit(client, "u1", "Hello")

    regenerate(client, "u1", "Hello", entry, assistant_ids(client)[-1])

    assert texts(client) == ["Hello", "answer 2"]


def test_regenerate_an_earlier_answer_drops_what_followed(client):
    entry = submit(client, "u1", "First")
    first_answer = assistant_ids(client)[0]
    entry = submit(client, "u2", "Second", entry)

    regenerate(client, "u1", "First", entry, first_answer)

    assert texts(client) == ["First", "answer 3"]


def test_edit_replaces_the_message_and_what_followed(client):
    entry = submit(client, "u1", "Helo")
    entry = submit(client, "u2", "Follow-up", entry)

    submit(client, "u1", "Hello", entry)  # same id, new text: an edit

    assert texts(client) == ["Hello", "answer 3"]


def test_the_replaced_turn_is_kept_as_a_branch(client, store):
    entry = submit(client, "u1", "Helo")

    submit(client, "u1", "Hello", entry)

    record = anyio.run(store.read_record, "c1")
    assert len(record.branches) == 1


def test_a_reopened_conversation_can_be_continued_after_an_edit(client):
    entry = submit(client, "u1", "Helo")
    entry = submit(client, "u1", "Hello", entry)

    submit(client, "u2", "And then?", entry)

    assert texts(client) == ["Hello", "answer 2", "And then?", "answer 3"]
