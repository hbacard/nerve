import os

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pydantic_ai import Agent

from nerve.agent import default_agent, load_agent, resolve_agent
from nerve.app import create_app
from nerve.config import Settings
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


def test_env_file_is_read_and_the_environment_wins(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("MODEL_NAME='from-the-file'\nBASE_URL=http://from-the-file/v1\nNERVE_AGENT=\n")
    monkeypatch.setenv("NERVE_ENV_FILE", str(env_file))
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.setenv("BASE_URL", "http://from-the-environment/v1")

    settings = Settings.from_env()

    assert settings.model_name == "from-the-file"
    assert settings.base_url == "http://from-the-environment/v1"
    assert settings.nerve_agent is None  # empty means unset


def test_env_file_does_not_change_the_process_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("MODEL_NAME=from-the-file\n")
    monkeypatch.setenv("NERVE_ENV_FILE", str(env_file))
    monkeypatch.delenv("MODEL_NAME", raising=False)

    Settings.from_env()

    assert "MODEL_NAME" not in os.environ


def test_env_file_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("NERVE_ENV_FILE", "")
    monkeypatch.delenv("MODEL_NAME", raising=False)

    assert Settings.from_env().model_name == "llama3.2"


def test_api_key_is_hidden_when_printed():
    settings = Settings(api_key="sk-secret")

    assert "sk-secret" not in repr(settings)
    assert settings.api_key.get_secret_value() == "sk-secret"


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("BASE_URL", "localhost:11434", "http://"),
        ("NERVE_AGENT", "agents.lab", "package.module:attribute"),
    ],
)
def test_wrong_settings_stop_the_backend_with_a_clear_message(monkeypatch, variable, value, message):
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert variable.lower() in str(error.value)
    assert message in str(error.value)


@pytest.mark.parametrize("spec", ["examples.custom_agent:agent", "examples.mcp_agent:agent"])
def test_the_examples_load(spec):
    assert isinstance(load_agent(spec), Agent)
