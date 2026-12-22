import sqlite3

import pytest
from pydantic_ai import Agent
from pydantic_ai.conversation import Conversation
from pydantic_ai.models.test import TestModel

from nerve.store import SqliteConversationStore
from tests.conftest import chat_body, sse_events


async def chat(store, conversation_id: str, prompt: str, answer: str = "Sure.", scope: str = "local") -> None:
    conversation = await store.load(conversation_id, scope=scope) or Conversation(
        conversation_id=conversation_id
    )
    result = await Agent(TestModel(custom_output_text=answer)).run(prompt, conversation=conversation)
    await store.save(result, scope=scope)


async def ids(store, query, scope="local") -> list[str]:
    return [r.record.conversation_id for r in await store.search(query, scope=scope)]


@pytest.mark.anyio
async def test_finds_words_in_questions_and_answers(store):
    await chat(store, "pid", "How do I tune a PID controller?", "Start with the proportional gain.")
    await chat(store, "pasta", "A recipe for carbonara?", "Eggs, pecorino, guanciale.")

    assert await ids(store, "proportional") == ["pid"]
    assert await ids(store, "carbonara") == ["pasta"]
    assert await ids(store, "nothing like this") == []


@pytest.mark.anyio
async def test_ignores_case_and_accented_capitals(store):
    await chat(store, "c1", "Le cours de l'élève", "Très bien.")

    assert await ids(store, "ÉLÈVE") == ["c1"]
    assert await ids(store, "TRÈS") == ["c1"]


@pytest.mark.anyio
async def test_finds_titles_and_returns_a_snippet(store):
    await chat(store, "c1", "Question about spectrometers", "The calibration lamp must warm up first.")
    await store.update("c1", title="Lab bench notes")

    by_title = (await store.search("bench"))[0]
    by_text = (await store.search("calibration"))[0]

    assert by_title.snippet is None
    assert "calibration lamp" in by_text.snippet


@pytest.mark.anyio
async def test_wildcards_are_searched_literally(store):
    await chat(store, "c1", "Is 100% enough?")
    await chat(store, "c2", "Is 1000 enough?")

    assert await ids(store, "100%") == ["c1"]
    assert await ids(store, "_") == []


@pytest.mark.anyio
async def test_only_searches_the_users_own_conversations(store):
    await chat(store, "mine", "secret plan", scope="user:alice")
    await chat(store, "theirs", "secret plan", scope="user:bob")

    assert await ids(store, "secret", scope="user:alice") == ["mine"]


def test_search_follows_edits(client):
    first = client.post(
        "/chat", json=chat_body("First version of the question", chat_id="c1", message_id="u1")
    )
    entry_id = [e for e in sse_events(first.text) if e["type"] == "data-conversation-saved"][-1]["data"][
        "entry_ids"
    ][-1]

    # An edit, as the UI sends it: the same message id with new text.
    client.post(
        "/chat",
        json=chat_body("Rewritten question", chat_id="c1", message_id="u1", pydanticAiEntryId=entry_id),
    )

    assert [r["id"] for r in client.get("/conversations", params={"q": "Rewritten"}).json()] == ["c1"]
    # The old text is gone from the messages; only the title, set from the first message, still has it.
    [old] = client.get("/conversations", params={"q": "First version"}).json()
    assert old["title"] == "First version of the question"
    assert old["snippet"] is None


@pytest.mark.anyio
async def test_deleted_conversations_leave_no_search_text(store):
    await chat(store, "c1", "Something to forget")

    await store.delete("c1")

    assert await ids(store, "forget") == []
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(*) FROM search_text").fetchone()[0] == 0


@pytest.mark.anyio
async def test_older_files_are_indexed_at_startup(tmp_path):
    path = tmp_path / "nerve.db"
    await chat(SqliteConversationStore(path), "c1", "Saved before search existed")
    with sqlite3.connect(path) as db:  # what a file from the previous version looks like
        db.execute("DROP TABLE search_text")
        db.execute("PRAGMA user_version = 0")

    reopened = SqliteConversationStore(path)

    assert await ids(reopened, "before search") == ["c1"]


def test_search_route(client):
    client.post("/chat", json=chat_body("Where is the oscilloscope?", chat_id="c1"))
    client.post("/chat", json=chat_body("Lunch ideas", chat_id="c2"))

    results = client.get("/conversations", params={"q": "oscilloscope"}).json()

    assert [r["id"] for r in results] == ["c1"]
    assert "oscilloscope" in results[0]["snippet"]


def test_empty_search_lists_everything(client):
    client.post("/chat", json=chat_body(chat_id="c1"))

    assert len(client.get("/conversations", params={"q": "  "}).json()) == 1
