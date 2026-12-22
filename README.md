# Nerve

[![CI](https://github.com/hbacard/nerve/actions/workflows/ci.yml/badge.svg)](https://github.com/hbacard/nerve/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![AI declaration](https://img.shields.io/badge/AI%20declaration-aidecl.yaml-8A2BE2.svg)](aidecl.yaml)

**A clean, self-hosted chat interface for your own [Pydantic AI](https://ai.pydantic.dev) agents.**

Write an agent in Python — your instructions, your tools, your model — and Nerve gives it a polished, streaming chat UI.
Runs on local or OpenAI-compatible models: Ollama, vLLM, or a LiteLLM proxy.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/screenshot-dark.png">
  <img alt="Nerve with its searchable conversation sidebar and model picker, answering a question: collapsed reasoning, a tool call, then a Markdown answer with highlighted Python code" src="docs/images/screenshot-light.png">
</picture>

## Features

- **Bring your own agent**: any Pydantic AI agent plugs in with one environment variable
- **Saved conversations** in a sidebar: reopen, rename, delete, **search**; titled automatically; one SQLite file
- **Model picker**: choose any model your server lists at `BASE_URL/models`, or a list you set
- **Edit a message or retry an answer**; the replaced version is kept in the conversation's history
- Answers stream in word by word
- Markdown rendering: headings, lists, tables, syntax-highlighted code with copy / download buttons
- Collapsible model reasoning ("Show thinking") and tool calls, with their inputs and outputs
- "Copy" to grab a whole answer as Markdown
- Light and dark mode, and a layout that works on phones
- Docker Compose deployment for a single user or a lab network, with HTTPS, a password, and private conversations per user

## Bring your own agent

Nerve is a UI for **your** agent. Anything that is a Pydantic AI `Agent` works — custom instructions,
tools that call your own code and services, toolsets, capabilities, another model or provider:

```python
# agents/lab.py
from pydantic_ai import Agent
from nerve.agent import model_from_settings  # reuses MODEL_NAME / BASE_URL / API_KEY

agent = Agent(model_from_settings(), instructions="You are our lab's assistant.")


@agent.tool_plain
def instrument_status(name: str) -> str:
    """Return the status of a lab instrument."""
    return lims.status(name)  # your own code
```

```bash
NERVE_AGENT=agents.lab:agent uv run uvicorn nerve.app:app --reload --port 8000
```

`NERVE_AGENT` takes `package.module:attribute`, where the attribute is an agent or a function that returns one.
Without it, Nerve uses a plain built-in assistant.

> [!IMPORTANT]
> **Install your agent's dependencies too.** If your agent imports packages Nerve doesn't ship, add them with
> `uv add some-package` (this updates `pyproject.toml` and `uv.lock`). In Docker, rebuild the image afterwards
> (`docker compose up -d --build`): the container only has the packages listed when it was built, and a missing one
> stops the backend at startup with a `ModuleNotFoundError`.

**MCP servers** plug in as toolsets: `Agent(..., toolsets=[MCPToolset("http://localhost:9000/mcp")])`.
If Nerve runs in Docker and the MCP server on your machine, `localhost` is the container itself: use
`http://host.docker.internal:9000/mcp` instead (on Linux, the MCP server must also listen on `0.0.0.0`).

Ready-to-run examples: [`examples/custom_agent.py`](examples/custom_agent.py) (tools) and
[`examples/mcp_agent.py`](examples/mcp_agent.py) (an MCP server). The
[developer guide](docs/DEVELOPER_GUIDE.md#3-bring-your-own-agent) covers the details.

## How it works

```
Browser (Next.js)  →  /api/chat  →  FastAPI /chat  →  your Pydantic AI agent  →  Ollama / vLLM / LiteLLM
                   ←  streamed answer (Vercel AI data stream)  ←
```

The FastAPI backend hands each request to Pydantic AI's `VercelAIAdapter`, which loads the conversation from
SQLite, runs the agent, streams text, reasoning and tool calls back to the Next.js frontend, and saves the new turn.

## Quick start (development)

You need **Python 3.12+** with [uv](https://docs.astral.sh/uv/), **Node.js 20+**, and a model server — for example
[Ollama](https://ollama.com) with a model pulled (`ollama pull llama3.2`).

**1. Backend** — from the project root:

```bash
uv sync
uv run uvicorn nerve.app:app --reload --port 8000
```

**2. Frontend** — in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Then open <http://localhost:3000>.

## Configuration

Set these as environment variables, or put them in a `.env` file at the project root (`cp .env.example .env`):
the backend loads it at startup, and Docker Compose reads it too. Real environment variables win over the file.

| Variable      | Purpose                                                  | Default                     |
|---------------|----------------------------------------------------------|-----------------------------|
| `MODEL_NAME`  | model name on the server                                 | `llama3.2`                  |
| `BASE_URL`    | address of the OpenAI-compatible server                  | `http://localhost:11434/v1` |
| `API_KEY`     | key, if the server needs one                             | `not-needed`                |
| `NERVE_AGENT` | your agent, as `package.module:attribute`                | built-in assistant          |
| `NERVE_MODELS` | models offered in the UI, comma-separated               | all of `BASE_URL/models`    |
| `NERVE_DB_PATH` | SQLite file for saved conversations (git-ignored)      | `data/nerve.db`             |
| `NERVE_USER_HEADER` | header naming the user, set by a trusted proxy (lab mode) | none: single user      |
| `BACKEND_URL` | where the frontend finds the backend (frontend side)     | `http://localhost:8000`     |

## Deploying

```bash
cp .env.example .env        # set MODEL_NAME, BASE_URL and, if you like, NERVE_AGENT
docker compose up -d --build
```

This serves Nerve on <http://127.0.0.1:3000> for the local machine only.
For a lab or VPN with HTTPS and a password, see the [production guide](docs/PRODUCTION_GUIDE.md).

## Development

```bash
uv run pytest                                  # backend tests
uv run ruff check . && uv run ruff format .    # lint and format Python
cd frontend && npm run lint && npm run typecheck
```

CI runs the same checks, builds the frontend and the Docker images on every push and pull request.

## Documentation

- [Developer guide](docs/DEVELOPER_GUIDE.md) — how the project works, custom agents, known pitfalls, troubleshooting
- [Production guide](docs/PRODUCTION_GUIDE.md) — Docker Compose deployment for private and lab use

## Status

Nerve is young. Not there yet: user accounts in the app itself (lab mode relies on the proxy's login),
search across conversations, file uploads, and tool approval in the UI.

## Why "Nerve"?

The name comes from the [nerve of a category](https://en.wikipedia.org/wiki/Nerve_(category_theory)) in math, which is built from sequences of composable arrows. There is no category theory here, but the idea is similar: an agent thinks in a sequence of steps, each one building on the last.

## AI disclosure

Nerve was built with the help of [Claude](https://claude.ai), Anthropic's AI assistant, which wrote most of the code
and documentation under the author's direction. The details are declared in [`aidecl.yaml`](aidecl.yaml), following
the [AI Declaration Format](https://ai-declaration.github.io/).

## License

[MIT](LICENSE)
