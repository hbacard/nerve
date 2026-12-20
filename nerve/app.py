"""The FastAPI app: one streaming chat route, plus a health check.

Run it with:  uvicorn nerve.app:app --reload --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic_ai.agent import AbstractAgent
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from starlette.requests import Request
from starlette.responses import Response

from nerve import __version__
from nerve.agent import resolve_agent
from nerve.config import Settings


def create_app(agent: AbstractAgent | None = None) -> FastAPI:
    """Build the app around an agent. Without one, it is chosen from the environment (`NERVE_AGENT`)."""
    chat_agent = agent if agent is not None else resolve_agent(Settings.from_env())

    app = FastAPI(title="Nerve", version=__version__)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Used by Docker to check that the backend is up."""
        return {"status": "ok"}

    @app.post("/chat")
    async def chat(request: Request) -> Response:
        """Read the messages sent by the UI, run the agent, stream the answer (Vercel AI format)."""
        response = await VercelAIAdapter.dispatch_request(request, agent=chat_agent, sdk_version=6)
        # "no-transform" stops the Next.js proxy from gzipping this response.
        # Gzip waits for the whole answer before sending it, so without this
        # the text would appear all at once instead of word by word.
        response.headers["Cache-Control"] = "no-cache, no-transform"
        return response

    return app


app = create_app()
