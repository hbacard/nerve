# Developer guide

How Nerve is built, so you can change it without breaking it.
To just run it, see the [README](../README.md). To deploy it, see the [production guide](PRODUCTION_GUIDE.md).

## 1. Overview

Two parts run side by side, each in its own terminal during development:

| Part     | Stack                      | Port   | Role                                                   |
|----------|----------------------------|--------|--------------------------------------------------------|
| Backend  | FastAPI + Pydantic AI      | `8000` | receives messages, runs the agent, streams the answer  |
| Frontend | Next.js + React + Tailwind | `3000` | shows the conversation in the browser                  |

The path of one message:

1. You type in the page (`frontend/app/page.tsx`). The `useChat` hook sends the conversation as `POST /api/chat`.
2. Next.js does not handle `/api/chat` itself: it **forwards** it to the backend (the `rewrites` rule in `frontend/next.config.ts`). The browser only ever talks to Next.js, so there is no CORS to configure.
3. FastAPI (`nerve/app.py`) hands the request to `VercelAIAdapter`, which reads the messages, runs the agent and returns the answer as **SSE** (Server-Sent Events): a series of small `data: {...}` events.
4. `useChat` reads these events and updates the page as they arrive.

The main events in the stream:

| Event             | Content                           | Shown as                          |
|-------------------|-----------------------------------|-----------------------------------|
| `reasoning-delta` | a piece of the model's reasoning  | the "Show thinking" block         |
| `text-delta`      | a piece of the answer             | Markdown rendered by Streamdown   |
| `finish`          | end of the answer                 | the Stop button turns back to Send |

## 2. Files

```
nerve/
├── nerve/                   # backend package
│   ├── app.py               # FastAPI app: /chat (streaming) and /health
│   ├── agent.py             # built-in agent, and loading your own (NERVE_AGENT)
│   └── config.py            # settings read from environment variables
├── examples/custom_agent.py # a custom agent with tools, ready to run
├── agents/                  # put your own agents here (git-ignored, mounted in Docker)
├── tests/                   # backend tests (pytest)
├── pyproject.toml, uv.lock  # Python dependencies and tool settings (uv, ruff, pytest)
├── Dockerfile               # backend image
├── compose.yaml             # deployment, single-user mode
├── compose.lab.yaml         # deployment, lab / VPN mode (adds Caddy)
├── deploy/Caddyfile         # HTTPS + password for lab mode
├── .env.example             # deployment settings, copy to .env
├── .github/workflows/ci.yml # CI: lint, tests, type check, builds
├── docs/
└── frontend/
    ├── Dockerfile           # frontend image (Next.js standalone build)
    ├── next.config.ts       # Tailwind (Turbopack), standalone output, /api/chat → backend
    ├── package.json         # JavaScript dependencies and scripts
    └── app/
        ├── layout.tsx       # shared HTML skeleton, fonts
        ├── globals.css      # Tailwind, theme colours
        └── page.tsx         # the whole chat interface
```

### The backend (`nerve/`)

- **`config.py`**: `Settings.from_env()` reads `MODEL_NAME`, `BASE_URL`, `API_KEY` and `NERVE_AGENT`.
- **`agent.py`**:
  - `model_from_settings()` builds an `OpenAIChatModel` for any OpenAI-compatible server;
  - `default_agent()` is the built-in assistant;
  - `load_agent("package.module:attribute")` imports your agent (or calls your factory function);
  - `resolve_agent()` picks yours if `NERVE_AGENT` is set, the built-in one otherwise.
- **`app.py`**: `create_app(agent=None)` builds the FastAPI app around an agent. `POST /chat` delegates everything to
  `VercelAIAdapter.dispatch_request(...)`; `GET /health` lets Docker check the backend is up.
  The module-level `app = create_app()` is what uvicorn serves.

### `frontend/app/page.tsx`

- `useChat(...)` provides `messages`, `sendMessage`, `status`, `stop` and `error`.
- Each message is a list of **parts** (`m.parts`): `text` parts are rendered with `<Streamdown>`, `reasoning` parts with
  the `Thoughts` component, and tool parts (`isToolUIPart`) with `ToolCall`, which shows the tool's name, input and output.
- `status` is `submitted` (request sent), `streaming` (answer arriving), `ready` or `error`.
- `chatId` identifies the conversation. "New chat" generates a new one, and `useChat` starts again from an empty message list. (Conversations are not saved yet.)
- Under each finished answer, `CopyButton` copies `answerText(m)`: every `text` part of the message as raw Markdown, without the reasoning. The latest answer always shows its actions; older ones only on hover.

## 3. Bring your own agent

Nerve does not care what your agent does, as long as it is a Pydantic AI agent. Write it in a module, then set
`NERVE_AGENT` to `package.module:attribute`:

```bash
NERVE_AGENT=examples.custom_agent:agent uv run uvicorn nerve.app:app --reload --port 8000
```

The attribute can be:

- an agent instance: `agent = Agent(...)`;
- a function with no arguments that returns one, if you prefer to build it lazily: `NERVE_AGENT=agents.lab:make_agent`.

**Where to put it.** In development, anywhere importable from the project root: `agents/` is meant for that, and git
ignores its contents so private agents stay private. In Docker, `./agents` is mounted into the backend container
(see the [production guide](PRODUCTION_GUIDE.md#custom-agents-in-docker)).

**Which model.** `nerve.agent.model_from_settings()` reuses `MODEL_NAME`, `BASE_URL` and `API_KEY`, so the same agent
works against Ollama, vLLM or LiteLLM. You can also pass any other Pydantic AI model or provider.

**Tools.** A tool is a plain decorated function; the model reads its docstring and type hints:

```python
@agent.tool_plain
def current_time() -> str:
    """Return the current date and time on the server."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")
```

The model must support tool calling (`qwen3`, `llama3.1` and later do, for example). The UI shows each call in a
collapsible "Used tool" block, with its input and output.

**Richer agents.** Toolsets, MCP servers, capabilities from `pydantic-ai-harness` (`uv sync --extra harness`), output
validators: if Pydantic AI supports it on the server side, Nerve streams it.

**Current limits.** Agents that need `deps` at run time are not supported yet (Nerve calls them without deps), and the
UI only renders text answers, not structured output types.

## 4. Common tasks

### Change the model or the server

No code change needed, just environment variables:

```bash
# Ollama (default)
MODEL_NAME=qwen3:8b uv run uvicorn nerve.app:app --reload --port 8000

# vLLM (careful: vLLM also defaults to port 8000, start it on another port)
MODEL_NAME=Qwen/Qwen3-8B BASE_URL=http://localhost:8001/v1 uv run uvicorn nerve.app:app --reload --port 8000

# LiteLLM proxy
MODEL_NAME=gpt-4o BASE_URL=http://localhost:4000/v1 API_KEY=sk-... uv run uvicorn nerve.app:app --reload --port 8000
```

### Change the built-in agent

Edit `default_agent()` or `DEFAULT_INSTRUCTIONS` in `nerve/agent.py`, or better, write your own agent (section 3).

### Run the checks

```bash
uv run pytest                     # backend tests
uv run ruff check .               # lint
uv run ruff format .              # format
cd frontend && npm run lint && npm run typecheck
```

The tests use fake models (`FunctionModel`, `TestModel`), so they need no model server. CI runs all of this, plus the
frontend build and the Docker image builds, on every push and pull request.

### Add a Python or JavaScript dependency

```bash
uv add some-package            # updates pyproject.toml and uv.lock
uv add --dev some-tool         # development-only tool
cd frontend && npm install pkg # updates package.json and package-lock.json
```

Commit the lock files: the Docker images install exactly what they contain.

### Change the backend port or address

The frontend finds the backend through the `BACKEND_URL` variable, read in `frontend/next.config.ts`
(default `http://localhost:8000`). Rewrites are fixed when Next.js starts in development and when it is built in production, so:

- in development, restart `npm run dev` after changing it: `BACKEND_URL=http://localhost:8023 npm run dev`;
- in Docker, it is a build argument (`http://backend:8000` in `compose.yaml`), so rebuild with `--build`.

### Change the look

Styles are Tailwind classes written directly in `page.tsx` (`rounded-3xl`, `bg-neutral-100`, ...).
Theme colours (light and dark) live in `frontend/app/globals.css`.

## 5. Known pitfalls (read before touching the config)

**The Tailwind rule in `next.config.ts`.**
With this version of Next.js, Tailwind goes through the `@tailwindcss/turbopack` loader, declared in `turbopack.rules`.
If that rule disappears, no class applies and everything ends up stuck in the top-left corner.

**The `no-transform` header in `nerve/app.py`.**
Next.js gzips the responses it forwards, and the compressor waits for the end of the response before sending anything.
The `/chat` route therefore returns `Cache-Control: no-cache, no-transform` to turn compression off for that response.
Without it, the text appears all at once instead of word by word. For the same reason, the Caddyfile has no `encode` directive.

**The `@source` lines in `globals.css`.**
Tailwind only generates the classes it finds in the code. The `@source "../node_modules/streamdown/..."` lines tell it to read Streamdown's code too.
Without them, Markdown and code blocks lose their styling.

**The `--muted`, `--border`, ... colours in `globals.css`.**
Streamdown uses the same colour names as shadcn/ui. Without these variables, borders turn black and thick.

**Fonts come from the `geist` package, not Google Fonts.**
`next/font/google` downloads fonts at build time, which fails on machines without internet access.
The `geist` npm package bundles them, so the build works offline.

**`localhost` versus `127.0.0.1`.**
On macOS, Node sometimes tries `localhost` over IPv6 (`::1`) while uvicorn only listens on IPv4.
If the Next.js terminal shows `ECONNREFUSED ::1:8000`, use `BACKEND_URL=http://127.0.0.1:8000`.

## 6. Troubleshooting

| Symptom                             | Likely cause                                 | What to do                                                    |
|-------------------------------------|----------------------------------------------|---------------------------------------------------------------|
| Red error under the messages        | model not found or model server stopped      | `ollama list`, check `MODEL_NAME` and `BASE_URL`              |
| No answer and no error              | the forwarding does not reach FastAPI        | check `BACKEND_URL` / the port, and the `npm run dev` terminal |
| Text arrives all at once            | the proxy compresses the stream              | check the `no-transform` header in `nerve/app.py`                |
| Page without styles                 | Tailwind rule missing from `next.config.ts`  | see section 5                                                 |
| No "Show thinking" block            | the model does not reason                    | `ollama show <model>` should list `thinking`                  |
| Backend fails at start, `NERVE_AGENT` in the error | wrong module path or attribute  | check `package.module:attribute`, run from the project root   |
| The agent never uses its tools      | the model does not support tool calling      | try a model with tool support (`qwen3`, `llama3.1`)           |

To test the backend alone, without the browser:

```bash
curl -N http://127.0.0.1:8000/chat \
  -H 'content-type: application/json' \
  -d '{"trigger":"submit-message","id":"c1","messages":[{"id":"m1","role":"user","parts":[{"type":"text","text":"Hello"}]}]}'
```

If `data: {"type":"text-delta",...}` lines scroll by, the backend works and the problem is on the frontend side.

## 7. Git workflow

One branch per change, merged into `main` once tested:

```bash
git checkout -b feat/my-feature   # or fix/..., docs/..., chore/...
# ... change, test ...
git add -A && git commit -m "What the change does"
git checkout main && git merge feat/my-feature
```

Prefixes: `feat/` (new feature), `fix/` (bug fix), `docs/` (documentation), `chore/` (maintenance, renaming, tooling).
Commit messages are written in English, in the imperative ("Add ...", "Fix ...").
