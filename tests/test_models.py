import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent
from pydantic_ai.models.function import AgentInfo, FunctionModel

from nerve import app as app_module
from nerve.app import create_app
from nerve.config import Settings
from nerve.models import ModelCatalog
from tests.conftest import chat_body, sse_events

SERVER_MODELS = {"object": "list", "data": [{"id": "qwen3:8b"}, {"id": "llama3.2"}, {"id": "mistral"}]}


def serving(payload: dict, status: int = 200):
    """A fake model server answering /models, which records the requests it gets."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json=payload)

    return handler, requests


def catalog_for(settings: Settings, handler) -> ModelCatalog:
    return ModelCatalog(settings, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def answering_as(name: str) -> FunctionModel:
    """A fake model whose answer is its own name, to see which model ran."""

    async def stream(_messages, _info: AgentInfo):
        yield name

    return FunctionModel(stream_function=stream)


def answer_text(response) -> str:
    return "".join(e["delta"] for e in sse_events(response.text) if e["type"] == "text-delta")


@pytest.mark.anyio
async def test_lists_the_server_models_with_the_default_first():
    handler, requests = serving(SERVER_MODELS)
    catalog = catalog_for(Settings(model_name="mistral", api_key="sk-test"), handler)

    result = await catalog.list()

    assert result.models == ["mistral", "llama3.2", "qwen3:8b"]
    assert result.source == "server"
    assert str(requests[0].url) == "http://localhost:11434/v1/models"
    assert requests[0].headers["authorization"] == "Bearer sk-test"


@pytest.mark.anyio
async def test_caches_the_server_list():
    handler, requests = serving(SERVER_MODELS)
    catalog = catalog_for(Settings(), handler)

    await catalog.list()
    await catalog.list()

    assert len(requests) == 1


@pytest.mark.anyio
async def test_falls_back_to_the_default_model_when_the_server_cannot_list():
    handler, _ = serving({"error": "not found"}, status=404)
    catalog = catalog_for(Settings(model_name="llama3.2"), handler)

    result = await catalog.list()

    assert result.models == ["llama3.2"]
    assert result.source == "default"


@pytest.mark.anyio
async def test_nerve_models_replaces_the_server_list():
    handler, requests = serving(SERVER_MODELS)
    catalog = catalog_for(Settings(model_name="llama3.2", nerve_models="qwen3:8b, llama3.2 ,"), handler)

    result = await catalog.list()

    assert result.models == ["llama3.2", "qwen3:8b"]
    assert requests == []


@pytest.fixture
def picker_client(store, monkeypatch) -> TestClient:
    """An app offering llama3.2 (default) and qwen3:8b, where every model answers with its own name."""
    monkeypatch.setattr(app_module, "model_from_settings", lambda _settings, name: answering_as(name))
    settings = Settings(model_name="llama3.2", nerve_models="llama3.2,qwen3:8b")
    agent = Agent(answering_as("the agent's own model"))
    return TestClient(create_app(agent, store=store, settings=settings, catalog=ModelCatalog(settings)))


def test_models_route(picker_client):
    assert picker_client.get("/models").json() == {"default": "llama3.2", "models": ["llama3.2", "qwen3:8b"]}


def test_chat_runs_on_the_picked_model(picker_client):
    response = picker_client.post("/chat", json=chat_body(model="qwen3:8b"))

    assert answer_text(response) == "qwen3:8b"


def test_the_default_model_keeps_the_agents_own_model(picker_client):
    # A custom agent may use another provider: picking the default must not replace its model.
    for body in (chat_body(chat_id="a"), chat_body(chat_id="b", model="llama3.2")):
        assert answer_text(picker_client.post("/chat", json=body)) == "the agent's own model"


def test_chat_rejects_a_model_that_is_not_offered(picker_client):
    response = picker_client.post("/chat", json=chat_body(model="gpt-unknown"))

    assert response.status_code == 400
    assert "gpt-unknown" in response.json()["detail"]
