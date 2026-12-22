"""An agent that uses the tools of an MCP server.

Run Nerve with it:

    NERVE_AGENT=examples.mcp_agent:agent uv run uvicorn nerve.app:app --reload --port 8000

Set the server's address with MCP_SERVER_URL, in the environment or in .env:

- Nerve and the MCP server both run on your machine: http://localhost:9000/mcp (the default).
- Nerve runs in Docker, the MCP server on your machine: http://host.docker.internal:9000/mcp.
  Inside the container, "localhost" is the container itself. On Linux, the MCP server must also
  listen on 0.0.0.0, not only on 127.0.0.1, for the container to reach it.
"""

from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset
from pydantic_settings import BaseSettings, SettingsConfigDict

from nerve.agent import model_from_settings
from nerve.config import DEFAULT_ENV_FILE


class McpSettings(BaseSettings):
    """Your agent's own settings, read like Nerve's: environment first, then .env."""

    model_config = SettingsConfigDict(env_file=DEFAULT_ENV_FILE, extra="ignore")

    mcp_server_url: str = "http://localhost:9000/mcp"


agent = Agent(
    model_from_settings(),
    instructions="You are a helpful assistant. Use the tools of the MCP server when they help.",
    # The tools are listed from the server when a run starts; nothing connects at import time.
    toolsets=[MCPToolset(McpSettings().mcp_server_url)],
)
