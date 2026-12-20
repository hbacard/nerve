import pytest
from fastapi.testclient import TestClient
from pydantic_ai import Agent

from nerve.agent import default_agent, load_agent, resolve_agent
from nerve.app import create_app
from nerve.config import Settings, load_env_file
from tests.conftest import chat_body, sse_events


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("MODEL_NAME", "qwen3:8b")
    monkeypatch.setenv("BASE_URL", "http://gpu-server:8001/v1")
    monkeypatch.setenv("NERVE_AGENT", "my_lab.agents:agent")

    settings = Settings.from_env()

    assert settings.model_name == "qwen3:8b"
    assert settings.base_url == "http://gpu-server:8001/v1"
    assert settings.nerve_agent == "my_lab.agents:agent"


def test_settings_defaults(monkeypatch):
    for name in ("MODEL_NAME", "BASE_URL", "API_KEY", "NERVE_AGENT", "NERVE_DB_PATH", "NERVE_USER_HEADER"):
        monkeypatch.delenv(name, raising=False)

    assert Settings.from_env() == Settings()


def test_default_agent_uses_the_configured_model():
    agent = default_agent(Settings(model_name="qwen3:8b"))

    assert agent.model.model_name == "qwen3:8b"


def test_load_agent_instance():
    assert isinstance(load_agent("tests.fake_agents:agent"), Agent)


def test_load_agent_factory():
    assert isinstance(load_agent("tests.fake_agents:make_agent"), Agent)


@pytest.mark.parametrize("spec", ["tests.fake_agents", "tests.fake_agents:", ":agent"])
def test_load_agent_rejects_bad_spec(spec):
    with pytest.raises(ValueError, match=r"package\.module:attribute"):
        load_agent(spec)


def test_load_agent_rejects_missing_attribute():
    with pytest.raises(ValueError, match="no attribute"):
        load_agent("tests.fake_agents:missing")


def test_load_agent_rejects_non_agents():
    with pytest.raises(TypeError, match="not a Pydantic AI agent"):
        load_agent("tests.fake_agents:not_an_agent")


def test_resolve_agent_prefers_the_custom_agent():
    agent = resolve_agent(Settings(nerve_agent="tests.fake_agents:agent"))

    assert agent is load_agent("tests.fake_agents:agent")


def test_app_answers_with_the_custom_agent(monkeypatch):
    monkeypatch.setenv("NERVE_AGENT", "tests.fake_agents:make_agent")
    client = TestClient(create_app())

    events = sse_events(client.post("/chat", json=chat_body()).text)

    text = "".join(e["delta"] for e in events if e["type"] == "text-delta")
    assert text == "from the factory"


def test_env_file_is_loaded_without_overriding_the_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("MODEL_NAME=from-the-file\nBASE_URL=http://from-the-file/v1\n")
    monkeypatch.setenv("NERVE_ENV_FILE", str(env_file))
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.setenv("BASE_URL", "http://from-the-environment/v1")

    load_env_file()
    settings = Settings.from_env()

    assert settings.model_name == "from-the-file"
    assert settings.base_url == "http://from-the-environment/v1"


def test_env_file_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("NERVE_ENV_FILE", "")
    monkeypatch.delenv("MODEL_NAME", raising=False)

    load_env_file()

    assert Settings.from_env().model_name == Settings().model_name
