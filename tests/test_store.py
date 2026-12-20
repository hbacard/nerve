import sqlite3

import pytest
from pydantic_ai import Agent
from pydantic_ai.conversation import Conversation
from pydantic_ai.conversation_store import ConversationConflict
from pydantic_ai.messages import ModelRequest, UserPromptPart
from pydantic_ai.models.test import TestModel

from nerve.store import TITLE_MAX_LENGTH, SqliteConversationStore, title_from_messages

pytestmark = pytest.mark.anyio

agent = Agent(TestModel(custom_output_text="Sure."))


async def chat(store, conversation_id: str, *prompts: str, scope: str = "local") -> None:
    """Run the agent on each prompt in turn, loading and saving the conversation like the app does."""
    for prompt in prompts:
        conversation = await store.load(conversation_id, scope=scope) or Conversation(
            conversation_id=conversation_id
        )
        result = await agent.run(prompt, conversation=conversation)
        await store.save(result, scope=scope)


async def test_saves_and_loads_a_conversation(store):
    await chat(store, "c1", "Hello", "And again")

    loaded = await store.load("c1")

    prompts = [p.content for m in loaded.messages if isinstance(m, ModelRequest) for p in m.parts]
    assert prompts == ["Hello", "And again"]


async def test_conversations_survive_a_restart(tmp_path):
    await chat(SqliteConversationStore(tmp_path / "db.sqlite"), "c1", "Hello")

    reopened = SqliteConversationStore(tmp_path / "db.sqlite")

    assert await reopened.load("c1") is not None


async def test_lists_most_recent_first_and_by_scope(store):
    await chat(store, "old", "First")
    await chat(store, "other-user", "Hi", scope="user:bob")
    await chat(store, "recent", "Second")

    listed = await store.list_conversations(scope="local")

    assert [r.conversation_id for r in listed] == ["recent", "old"]


async def test_titles_a_conversation_after_its_first_message(store):
    await chat(store, "c1", "How do I tune a PID controller?", "Thanks")

    record = await store.read_record("c1")

    assert record.title == "How do I tune a PID controller?"


async def test_keeps_a_title_the_user_set(store):
    await chat(store, "c1", "Hello")
    await store.update("c1", title="My title")

    await chat(store, "c1", "Another question")

    assert (await store.read_record("c1")).title == "My title"


async def test_a_stale_save_is_rejected(store):
    await chat(store, "c1", "Hello")
    stale = await store.load("c1")
    await chat(store, "c1", "Meanwhile, in another tab")

    result = await agent.run("Late", conversation=stale)

    with pytest.raises(ConversationConflict):
        await store.save(result)


async def test_delete_erases_the_messages_from_the_file(store):
    await chat(store, "c1", "a secret only in c1")
    await chat(store, "c2", "something else")

    await store.delete("c1")

    assert await store.load("c1") is None
    assert await store.load("c2") is not None
    with sqlite3.connect(store.path) as db:
        rows = db.execute("SELECT entry FROM entries").fetchall()
    assert not any("a secret only in c1" in entry for (entry,) in rows)


async def test_delete_keeps_messages_a_fork_still_uses(store):
    await chat(store, "c1", "shared start")
    await store.fork("c1", new_conversation_id="c2", scope="local")

    await store.delete("c1")

    forked = await store.load("c2")
    assert any(isinstance(m, ModelRequest) and m.parts[0].content == "shared start" for m in forked.messages)


async def test_load_with_limit_returns_the_last_messages(store):
    await chat(store, "c1", "one", "two", "three")

    entries = await store.load_entries("c1", limit=2)

    assert len(entries) == 2
    assert entries[-1].message == (await store.load("c1")).messages[-1]


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("  Hello   world  ", "Hello world"),
        ("x" * TITLE_MAX_LENGTH, "x" * TITLE_MAX_LENGTH),
        ("word " * 30, ("word " * 11).strip() + "…"),
        ("", None),
    ],
)
def test_title_from_messages(text, title):
    assert title_from_messages([ModelRequest(parts=[UserPromptPart(text)])]) == title
