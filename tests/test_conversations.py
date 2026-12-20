from tests.conftest import chat_body, sse_events


def saved_entry_id(response_text: str) -> str:
    """The last stored entry id, from the data-conversation-saved part sent after each save."""
    saved = [e for e in sse_events(response_text) if e["type"] == "data-conversation-saved"]
    return saved[-1]["data"]["entry_ids"][-1]


def test_a_chat_is_saved_and_listed(client):
    client.post("/chat", json=chat_body("What is a simplicial set?", chat_id="c1"))

    listed = client.get("/conversations").json()

    assert [(c["id"], c["title"]) for c in listed] == [("c1", "What is a simplicial set?")]


def test_a_conversation_can_be_reopened_and_continued(client):
    first = client.post("/chat", json=chat_body("Hello", chat_id="c1"))
    entry_id = saved_entry_id(first.text)

    client.post(
        "/chat", json=chat_body("Second question", chat_id="c1", message_id="m2", pydanticAiEntryId=entry_id)
    )
    detail = client.get("/conversations/c1").json()

    texts = [p["text"] for m in detail["messages"] for p in m["parts"] if p["type"] == "text"]
    assert texts == ["Hello", "Hello there!", "Second question", "Hello there!"]
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["entry_id"] is not None


def test_reasoning_is_kept_when_reopening(client):
    client.post("/chat", json=chat_body(chat_id="c1"))

    detail = client.get("/conversations/c1").json()

    assert {"type": "reasoning", "text": "The user says hello.", "state": "done"} in detail["messages"][1][
        "parts"
    ]


def test_a_stale_tab_cannot_overwrite_newer_messages(client):
    first = client.post("/chat", json=chat_body("Hello", chat_id="c1"))
    stale_entry = saved_entry_id(first.text)
    client.post(
        "/chat", json=chat_body("From tab A", chat_id="c1", message_id="m2", pydanticAiEntryId=stale_entry)
    )

    late = client.post(
        "/chat", json=chat_body("From tab B", chat_id="c1", message_id="m3", pydanticAiEntryId=stale_entry)
    )

    assert any(e["type"] == "error" for e in sse_events(late.text))
    texts = [p.get("text") for m in client.get("/conversations/c1").json()["messages"] for p in m["parts"]]
    assert "From tab B" not in texts


def test_rename(client):
    client.post("/chat", json=chat_body(chat_id="c1"))

    renamed = client.patch("/conversations/c1", json={"title": "  Lab notes  "})

    assert renamed.status_code == 200
    assert client.get("/conversations").json()[0]["title"] == "Lab notes"


def test_rename_rejects_an_empty_title(client):
    client.post("/chat", json=chat_body(chat_id="c1"))

    assert client.patch("/conversations/c1", json={"title": ""}).status_code == 422


def test_delete(client):
    client.post("/chat", json=chat_body(chat_id="c1"))

    assert client.delete("/conversations/c1").status_code == 204
    assert client.get("/conversations").json() == []
    assert client.get("/conversations/c1").status_code == 404


def test_unknown_conversation_is_not_found(client):
    assert client.get("/conversations/nope").status_code == 404
    assert client.patch("/conversations/nope", json={"title": "x"}).status_code == 404
    assert client.delete("/conversations/nope").status_code == 404


def test_lab_users_only_see_their_own_conversations(lab_client):
    alice, bob = {"X-Nerve-User": "alice"}, {"X-Nerve-User": "bob"}
    lab_client.post("/chat", json=chat_body("Alice's question", chat_id="a1"), headers=alice)

    assert [c["id"] for c in lab_client.get("/conversations", headers=alice).json()] == ["a1"]
    assert lab_client.get("/conversations", headers=bob).json() == []
    assert lab_client.get("/conversations/a1", headers=bob).status_code == 404
    assert lab_client.delete("/conversations/a1", headers=bob).status_code == 404
    assert (
        lab_client.post("/chat", json=chat_body("Bob writes in", chat_id="a1"), headers=bob).status_code
        == 404
    )


def test_lab_mode_requires_a_user(lab_client):
    assert lab_client.get("/conversations").status_code == 401
    assert lab_client.post("/chat", json=chat_body()).status_code == 401
