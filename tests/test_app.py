from tests.conftest import chat_body, sse_events


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_streams_server_sent_events(client):
    response = client.post("/chat", json=chat_body())

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")


def test_chat_disables_proxy_compression(client):
    # Without no-transform, the Next.js proxy gzips the stream and the UI stops streaming.
    response = client.post("/chat", json=chat_body())

    assert "no-transform" in response.headers["cache-control"]


def test_chat_answer_arrives_in_pieces(client):
    events = sse_events(client.post("/chat", json=chat_body()).text)

    deltas = [e["delta"] for e in events if e["type"] == "text-delta"]
    assert deltas == ["Hello ", "there!"]
    assert events[-1]["type"] == "finish"


def test_chat_streams_reasoning_before_the_answer(client):
    events = sse_events(client.post("/chat", json=chat_body()).text)
    types = [e["type"] for e in events]

    reasoning = "".join(e["delta"] for e in events if e["type"] == "reasoning-delta")
    assert reasoning == "The user says hello."
    assert types.index("reasoning-end") < types.index("text-start")


def test_chat_rejects_a_malformed_request(client):
    response = client.post("/chat", json={"nothing": "useful"})

    assert response.status_code == 422
