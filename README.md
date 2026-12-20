# Nerve

A clean, self-hosted chat interface for **Pydantic AI** agents, served by **FastAPI** and rendered with **Next.js**.
Bring your own model: anything that speaks the OpenAI API works — Ollama, vLLM, or a LiteLLM proxy.

> *In category theory, the nerve of a category is the simplicial set built from its chains of arrows — objects of Δ, the finite ordinals. Here it is the part of your stack that carries the signals between you and your agents.*

```
Browser (Next.js)  →  /api/chat  →  FastAPI /chat  →  Pydantic AI agent  →  Ollama / vLLM / LiteLLM
                   ←  streamed answer  ←
```

## Features

- Answers stream in word by word
- Markdown rendering: headings, lists, tables, syntax-highlighted code in any language, with copy / download buttons
- Collapsible model reasoning ("Show thinking") for models that think
- "New chat" button, and "Copy" to grab a whole answer as Markdown
- Automatic light / dark mode
- Docker Compose deployment for a single user or a lab network

## Quick start (development)

You need **Python 3.12+** with [uv](https://docs.astral.sh/uv/), **Node.js 20+**, and a model server — for example [Ollama](https://ollama.com) with a model pulled (`ollama pull llama3.2`).

**1. Backend** — from the project root:

```bash
uv sync
MODEL_NAME=llama3.2 uv run uvicorn main:app --reload --port 8000
```

**2. Frontend** — in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Then open <http://localhost:3000>.

## Choosing the model

The backend reads three environment variables:

| Variable     | Purpose                                  | Default                     |
|--------------|------------------------------------------|-----------------------------|
| `MODEL_NAME` | model name on the server                 | `llama3.2`                  |
| `BASE_URL`   | address of the OpenAI-compatible server  | `http://localhost:11434/v1` |
| `API_KEY`    | key, if the server needs one             | `not-needed`                |

Example with a LiteLLM proxy:

```bash
MODEL_NAME=gpt-4o BASE_URL=http://localhost:4000/v1 API_KEY=sk-... uv run uvicorn main:app --reload --port 8000
```

## Deploying

```bash
cp .env.example .env        # set MODEL_NAME and BASE_URL
docker compose up -d --build
```

This serves Nerve on <http://127.0.0.1:3000> for the local machine only.
For a lab or VPN with HTTPS and a password, see the [production guide](docs/PRODUCTION_GUIDE.md).

## Documentation

- [Developer guide](docs/DEVELOPER_GUIDE.md) — how the project works, how to change it, known pitfalls, troubleshooting
- [Production guide](docs/PRODUCTION_GUIDE.md) — Docker Compose deployment for private and lab use

## AI disclosure

Nerve was built with the help of [Claude](https://claude.ai), Anthropic's AI assistant, which wrote most of the code and documentation under the author's direction. The details are declared in [`aidecl.yaml`](aidecl.yaml), following the [AI Declaration Format](https://ai-declaration.github.io/).

## License

[MIT](LICENSE)
