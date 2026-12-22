# Your agents

Put your own Pydantic AI agents here, then point Nerve at one with `NERVE_AGENT`:

```bash
# agents/my_agent.py defines `agent = Agent(...)`
NERVE_AGENT=agents.my_agent:agent
```

This folder is mounted into the backend container by `compose.yaml`, and everything in it except
this README is ignored by git, so your agents stay private. See
[examples/custom_agent.py](../examples/custom_agent.py) for a starting point.

**Dependencies.** If your agent imports packages Nerve doesn't ship, add them with `uv add some-package`, then, in
Docker, rebuild the image (`docker compose up -d --build`). The container only has the packages it was built with.

**Services on your machine** (an MCP server, a database...): from inside Docker, reach them at
`host.docker.internal`, not `localhost`. See [examples/mcp_agent.py](../examples/mcp_agent.py).
