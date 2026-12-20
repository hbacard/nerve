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
3. FastAPI (`main.py`) hands the request to `VercelAIAdapter`, which reads the messages, runs the agent and returns the answer as **SSE** (Server-Sent Events): a series of small `data: {...}` events.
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
├── main.py                  # backend: model, agent, /chat and /health routes
├── pyproject.toml, uv.lock  # Python dependencies (managed with uv)
├── Dockerfile               # backend image
├── compose.yaml             # deployment, single-user mode
├── compose.lab.yaml         # deployment, lab / VPN mode (adds Caddy)
├── deploy/Caddyfile         # HTTPS + password for lab mode
├── .env.example             # deployment settings, copy to .env
├── docs/
└── frontend/
    ├── Dockerfile           # frontend image (Next.js standalone build)
    ├── next.config.ts       # Tailwind (Turbopack), standalone output, /api/chat → backend
    ├── package.json         # JavaScript dependencies
    └── app/
        ├── layout.tsx       # shared HTML skeleton, fonts
        ├── globals.css      # Tailwind, theme colours
        └── page.tsx         # the whole chat interface
```

### `main.py`

Three blocks, in order:

1. **The model**: `OpenAIChatModel` + `OpenAIProvider(base_url=...)`. Any server that speaks the OpenAI API works.
2. **The agent**: `Agent(model, instructions=...)`. This is where your harness lives: instructions, tools, and so on.
3. **The routes**: `POST /chat` delegates everything to `VercelAIAdapter.dispatch_request(...)`; `GET /health` lets Docker check the backend is up.

### `frontend/app/page.tsx`

- `useChat(...)` provides `messages`, `sendMessage`, `status`, `stop` and `error`.
- Each message is a list of **parts** (`m.parts`). `text` parts are rendered with `<Streamdown>`, `reasoning` parts with the `Thoughts` component.
- `status` is `submitted` (request sent), `streaming` (answer arriving), `ready` or `error`.
- `chatId` identifies the conversation. "New chat" generates a new one, and `useChat` starts again from an empty message list. (Conversations are not saved yet.)
- Under each finished answer, `CopyButton` copies `answerText(m)`: every `text` part of the message as raw Markdown, without the reasoning. The latest answer always shows its actions; older ones only on hover.

## 3. Common tasks

### Change the model or the server

No code change needed, just environment variables:

```bash
# Ollama (default)
MODEL_NAME=qwen3:8b uv run uvicorn main:app --reload --port 8000

# vLLM (careful: vLLM also defaults to port 8000, start it on another port)
MODEL_NAME=Qwen/Qwen3-8B BASE_URL=http://localhost:8001/v1 uv run uvicorn main:app --reload --port 8000

# LiteLLM proxy
MODEL_NAME=gpt-4o BASE_URL=http://localhost:4000/v1 API_KEY=sk-... uv run uvicorn main:app --reload --port 8000
```

### Change how the agent behaves

Edit `instructions=` in `main.py`. With `--reload`, uvicorn restarts by itself.

### Give the agent a tool

A tool is a plain decorated Python function:

```python
@agent.tool_plain
def current_time() -> str:
    """Return the current time."""  # the model reads the docstring
    from datetime import datetime
    return datetime.now().strftime("%H:%M")
```

The model must support tool calling (`qwen3`, `llama3.1` and later do, for example).
The page does not show tool calls yet, only the final answer.

### Add a Python or JavaScript dependency

```bash
uv add some-package            # updates pyproject.toml and uv.lock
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

## 4. Known pitfalls (read before touching the config)

**The Tailwind rule in `next.config.ts`.**
With this version of Next.js, Tailwind goes through the `@tailwindcss/turbopack` loader, declared in `turbopack.rules`.
If that rule disappears, no class applies and everything ends up stuck in the top-left corner.

**The `no-transform` header in `main.py`.**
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

## 5. Troubleshooting

| Symptom                             | Likely cause                                 | What to do                                                    |
|-------------------------------------|----------------------------------------------|---------------------------------------------------------------|
| Red error under the messages        | model not found or model server stopped      | `ollama list`, check `MODEL_NAME` and `BASE_URL`              |
| No answer and no error              | the forwarding does not reach FastAPI        | check `BACKEND_URL` / the port, and the `npm run dev` terminal |
| Text arrives all at once            | the proxy compresses the stream              | check the `no-transform` header in `main.py`                  |
| Page without styles                 | Tailwind rule missing from `next.config.ts`  | see section 4                                                 |
| No "Show thinking" block            | the model does not reason                    | `ollama show <model>` should list `thinking`                  |

To test the backend alone, without the browser:

```bash
curl -N http://127.0.0.1:8000/chat \
  -H 'content-type: application/json' \
  -d '{"trigger":"submit-message","id":"c1","messages":[{"id":"m1","role":"user","parts":[{"type":"text","text":"Hello"}]}]}'
```

If `data: {"type":"text-delta",...}` lines scroll by, the backend works and the problem is on the frontend side.

## 6. Git workflow

One branch per change, merged into `main` once tested:

```bash
git checkout -b feat/my-feature   # or fix/..., docs/..., chore/...
# ... change, test ...
git add -A && git commit -m "What the change does"
git checkout main && git merge feat/my-feature
```

Prefixes: `feat/` (new feature), `fix/` (bug fix), `docs/` (documentation), `chore/` (maintenance, renaming, tooling).
Commit messages are written in English, in the imperative ("Add ...", "Fix ...").
