# Your agents

Put your own Pydantic AI agents here, then point Nerve at one with `NERVE_AGENT`:

```bash
# agents/my_agent.py defines `agent = Agent(...)`
NERVE_AGENT=agents.my_agent:agent
```

This folder is mounted into the backend container by `compose.yaml`, and everything in it except
this README is ignored by git, so your agents stay private. See
[examples/custom_agent.py](../examples/custom_agent.py) for a starting point.
