# Production guide (private and lab use)

How to run Nerve as a long-lived service with Docker Compose. Two modes:

| Mode            | Who uses it                                   | Reached at                     | Protection                         |
|-----------------|-----------------------------------------------|--------------------------------|------------------------------------|
| **Single user** | you, on your own machine with local LLMs      | `http://127.0.0.1:3000`        | only the local machine can connect |
| **Lab / VPN**   | several people on a lab network or VPN        | `https://nerve.your-lab.org`   | HTTPS + password (Caddy)           |

> **Nerve has no user accounts of its own.** In lab mode, Caddy asks for a login and tells Nerve who signed in,
> so each login only sees its own conversations. Give each person their own login (section 5); people who share a
> login share their conversations.
> Never expose single-user mode on a network, and never publish either mode on the open internet without that password.

## 1. Prerequisites

- Docker Engine with the Compose plugin **v2.24 or later** (`docker compose version`), or Docker Desktop on macOS / Windows.
- A model server reachable from the machine: Ollama, vLLM or a LiteLLM proxy (see [section 4](#4-connecting-a-model-server)).
- The project: `git clone <your-repo-url> nerve && cd nerve`.

## 2. Configure

```bash
cp .env.example .env
```

Edit `.env`:

| Variable       | Used by      | Meaning                                                            |
|----------------|--------------|--------------------------------------------------------------------|
| `MODEL_NAME`   | both modes   | model name on the server, e.g. `llama3.2`, `qwen3:8b`              |
| `BASE_URL`     | both modes   | OpenAI-compatible endpoint, **as seen from inside Docker**         |
| `API_KEY`      | both modes   | key for the model server, if it needs one                          |
| `NERVE_AGENT`  | both modes   | your own agent, `package.module:attribute`; empty = built-in one   |
| `NERVE_MODELS` | both modes   | models offered in the UI, comma-separated; empty = all the server lists |
| `NERVE_PORT`   | single user  | local port for the UI (default `3000`)                             |
| `NERVE_DOMAIN` | lab          | the name people type in their browser                              |
| `NERVE_USER`   | lab          | login name                                                         |
| `NERVE_PASSWORD_HASH` | lab   | bcrypt hash of the password (see section 5)                        |

`.env` holds secrets: it is ignored by git, keep it that way.

## 3. Single-user mode

```bash
docker compose up -d --build
```

Open <http://127.0.0.1:3000>. The first build takes a few minutes; later starts are instant.

What this starts:

- `backend` — FastAPI + the agent. It has **no published port**: only the frontend can reach it, through Docker's internal network.
- `frontend` — the Next.js app, published on `127.0.0.1` only, so other machines cannot connect.

**Using it from another computer** (for example a laptop, with Nerve on a workstation): use an SSH tunnel instead of opening the port.

```bash
ssh -N -L 3000:127.0.0.1:3000 you@workstation
```

Then open <http://127.0.0.1:3000> on the laptop.

## 4. Connecting a model server

`BASE_URL` is read **inside the backend container**, where `localhost` means the container itself.
Use one of these:

**Ollama on the same machine (macOS / Windows with Docker Desktop)**

```
BASE_URL=http://host.docker.internal:11434/v1
```

**Ollama on the same machine (Linux)**

On Linux, Ollama only listens on `127.0.0.1` by default, which containers cannot reach. Make it listen on all interfaces:

```bash
sudo systemctl edit ollama
#   [Service]
#   Environment="OLLAMA_HOST=0.0.0.0:11434"
sudo systemctl restart ollama
```

Ollama has no authentication: make sure your firewall blocks port `11434` from other machines (`sudo ufw deny 11434` with ufw).
Then use `BASE_URL=http://host.docker.internal:11434/v1`.

**Ollama inside Docker** (simplest on a dedicated server)

```bash
# .env:  BASE_URL=http://ollama:11434/v1
docker compose --profile ollama up -d --build
docker compose exec ollama ollama pull llama3.2
```

Models are stored in the `ollama` volume and survive restarts. To use an NVIDIA GPU (requires the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)),
create `compose.override.yaml` next to `compose.yaml` — Compose loads it automatically:

```yaml
services:
  ollama:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

**vLLM or LiteLLM on the same machine**

```
BASE_URL=http://host.docker.internal:8001/v1     # vLLM started with --port 8001
BASE_URL=http://host.docker.internal:4000/v1     # LiteLLM proxy
API_KEY=...                                       # if the server requires one
```

**A model server on another machine of the lab**

```
BASE_URL=http://gpu-server.lab:11434/v1
```

### Custom agents in Docker

Your agents go in the `agents/` folder next to `compose.yaml`. It is mounted read-only into the backend container,
so editing an agent only needs a restart, not a rebuild:

```bash
# agents/lab.py defines `agent = Agent(...)`; in .env:  NERVE_AGENT=agents.lab:agent
docker compose up -d                 # after editing the agent itself: docker compose restart backend
```

The bundled examples work out of the box: `NERVE_AGENT=examples.custom_agent:agent`, or
`NERVE_AGENT=examples.mcp_agent:agent` with an MCP server (below).

**Dependencies.** The image contains Nerve's packages and nothing else. If your agent imports another package, add it
to your copy of Nerve with `uv add some-package` (this updates `pyproject.toml` and `uv.lock`), then rebuild:
`docker compose up -d --build`. A restart is not enough: a package missing from the image stops the backend at
startup with a `ModuleNotFoundError` (see `docker compose logs backend`).

**Your agent's own settings.** Compose only passes the variables listed in `compose.yaml` to the backend. Pass yours
in a `compose.override.yaml` next to it (Compose loads it automatically):

```yaml
services:
  backend:
    environment:
      MCP_SERVER_URL: ${MCP_SERVER_URL:-http://host.docker.internal:9000/mcp}
      LIMS_TOKEN: ${LIMS_TOKEN:?set LIMS_TOKEN in .env}
```

**MCP servers and other services on the host.** Inside the container, `localhost` is the container itself. To reach
an MCP server (or any service) running on the machine that runs Docker, use `host.docker.internal`, which
`compose.yaml` maps to the host on every platform:

```
MCP_SERVER_URL=http://host.docker.internal:9000/mcp
```

On Linux, the service must also listen on all interfaces (`0.0.0.0`), not only on `127.0.0.1`; keep its port closed
to other machines with the firewall if it has no authentication. An MCP server on another machine is reached by its
usual name or address. An MCP server started by the agent itself (stdio, `MCPToolset("server.py")`) runs inside the
container: its script and dependencies must be in the image, like the agent's.

## 5. Lab / VPN mode

This adds [Caddy](https://caddyserver.com) in front of Nerve. Caddy terminates HTTPS, asks for a password, and is the only service published on the network (ports 80 and 443).

**1. Pick a name** that people's machines resolve to this server, for example `nerve.lab.example` in the lab DNS or the VPN's DNS. Put it in `.env` as `NERVE_DOMAIN`.

**2. Create the password hash:**

```bash
docker run --rm caddy:2 caddy hash-password --plaintext 'choose-a-strong-password'
```

Put the output in `.env`, **inside single quotes** (the hash contains `$` signs that Compose would otherwise try to expand):

```
NERVE_USER=lab
NERVE_PASSWORD_HASH='$2a$14$...'
```

**3. Start both files together:**

```bash
docker compose -f compose.yaml -f compose.lab.yaml up -d --build
```

**4. HTTPS certificate.** `deploy/Caddyfile` uses `tls internal`: Caddy signs its own certificate, which suits a name with no public DNS. Browsers will warn until they trust Caddy's root certificate. Export it once and install it on the lab machines (or in your organisation's trust store):

```bash
docker compose -f compose.yaml -f compose.lab.yaml cp caddy:/data/caddy/pki/authorities/local/root.crt ./nerve-root.crt
```

If `NERVE_DOMAIN` is a public domain pointing at this server with ports 80/443 reachable from the internet, delete the `tls internal` line instead: Caddy then gets a Let's Encrypt certificate automatically.

**5. Optional: restrict to the VPN.** To refuse anyone outside the VPN range even before the password prompt, add this inside the site block of `deploy/Caddyfile` (adapt the range):

```
@outside not remote_ip 10.8.0.0/24
respond @outside 403
```

**Several logins.** Each login gets its own private conversations: Caddy passes the signed-in name to Nerve in the
`X-Nerve-User` header (`NERVE_USER_HEADER` in `compose.lab.yaml`), and Nerve only shows a user their own chats.
Add one line per person inside `basic_auth`, each with its own hash:

```
basic_auth {
	alice $2a$14$...
	bob   $2a$14$...
}
```

## 6. Day-to-day operations

To avoid repeating `-f compose.yaml -f compose.lab.yaml` in lab mode, add this to `.env`:

```
COMPOSE_FILE=compose.yaml:compose.lab.yaml
```

| Task                         | Command                                              |
|------------------------------|------------------------------------------------------|
| See what is running          | `docker compose ps`                                  |
| Follow the logs              | `docker compose logs -f` (or `logs -f backend`)      |
| Restart after editing `.env` | `docker compose up -d`                               |
| Update to the latest code    | `git pull && docker compose up -d --build`           |
| Stop                         | `docker compose down`                                |
| Clean old images             | `docker image prune`                                 |

Services restart automatically after a crash or a reboot (`restart: unless-stopped`), as long as Docker itself starts at boot (`sudo systemctl enable docker` on Linux).

**Health check.** The backend exposes `GET /health`. `docker compose ps` shows `healthy` once it answers; the frontend waits for it before starting.

### Saved conversations

Conversations are saved in a SQLite file, `/app/data/nerve.db`, inside the `nerve-data` Docker volume. They survive
restarts, rebuilds and updates; `docker compose down -v` deletes the volume, and every conversation with it.

**Back up** while Nerve runs, with SQLite's own backup (a plain file copy can catch it mid-write):

```bash
docker compose exec backend python -c "import sqlite3; s = sqlite3.connect('/app/data/nerve.db'); d = sqlite3.connect('/app/data/backup.db'); s.backup(d); d.close()"
docker compose cp backend:/app/data/backup.db ./nerve-backup-$(date +%F).db
docker compose exec backend rm /app/data/backup.db
```

**Restore** a backup:

```bash
docker compose stop backend
docker compose cp ./nerve-backup-2026-12-20.db backend:/app/data/nerve.db
docker compose start backend
```

**Privacy.** The file holds every conversation in plain text. Keep backups as private as the server itself, and out
of git (`*.db` is ignored). Deleting a conversation in the UI removes its messages from the file. Also back up `.env`;
in lab mode, the `caddy_data` volume holds the certificates, and losing it only means re-exporting the root certificate.

## 7. Security checklist

- [ ] `.env` and the conversations database (`data/`, `*.db`) are not committed (both are in `.gitignore`).
- [ ] Backups of `nerve.db` are stored as privately as the server: they contain every conversation.
- [ ] Single-user mode: the UI is bound to `127.0.0.1` (default in `compose.yaml`). Remote access goes through an SSH tunnel.
- [ ] Lab mode: one login per person, strong passwords, the hashes in single quotes, and only ports 80/443 open on the server's firewall.
- [ ] `NERVE_USER_HEADER` is only set behind Caddy (as in `compose.lab.yaml`): anyone who can reach the backend directly could otherwise claim to be any user.
- [ ] The model server (Ollama, vLLM) is not reachable from outside the machine or the lab network: it has no authentication of its own.
- [ ] The backend container has no published port (default). Do not add one.
- [ ] Images run as non-root users (default in both Dockerfiles).
- [ ] Update regularly: `git pull && docker compose up -d --build`.

## 8. Troubleshooting

| Symptom                                           | Likely cause / fix                                                                                   |
|---------------------------------------------------|------------------------------------------------------------------------------------------------------|
| Red "Error" under the message                     | `docker compose logs backend`. Usually a wrong `MODEL_NAME` or a `BASE_URL` the container can't reach. |
| `Connection refused` to `host.docker.internal`    | Linux: the model server listens on `127.0.0.1` only (see section 4).                                  |
| `frontend` never starts                           | The backend is not healthy: `docker compose logs backend`.                                           |
| Answers appear all at once instead of streaming   | Something between the browser and Nerve compresses or buffers (another proxy, an `encode` directive in Caddy). |
| Browser certificate warning (lab mode)            | Install Caddy's root certificate (section 5, step 4).                                                |
| Sidebar says "The server answered 401" (lab mode) | Caddy is not passing the user: check the `header_up X-Nerve-User` line in `deploy/Caddyfile`.        |
| Conversations gone after an update                | The `nerve-data` volume was removed (`down -v`): restore a backup (section 6).                       |
| Login prompt keeps coming back                    | Wrong hash: regenerate it, keep the single quotes, then `docker compose up -d`.                      |
| Backend restarts in a loop, `NERVE_AGENT` in the logs | wrong `package.module:attribute`, or the module is not in `agents/` |
| Build fails on `npm ci`                           | `package-lock.json` out of date: run `npm install` in `frontend/` and commit the lock file.          |
