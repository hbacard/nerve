"""The FastAPI app: the streaming chat route, the conversations and models APIs, and a health check.

Run it with:  uvicorn nerve.app:app --reload --port 8000
"""

from __future__ import annotations

import json
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from pydantic_ai.agent import AbstractAgent
from pydantic_ai.conversation_store import ConversationRecord, ConversationStore
from pydantic_ai.ui.vercel_ai import VercelAIAdapter

from nerve import __version__
from nerve.agent import model_from_settings, resolve_agent
from nerve.config import Settings
from nerve.models import ModelCatalog
from nerve.store import SqliteConversationStore

LOCAL_SCOPE = "local"
"""Owner of every conversation in single-user mode."""

SDK_VERSION = 6
"""The AI SDK version the frontend uses."""


class ConversationSummary(BaseModel):
    """One line of the sidebar."""

    id: str
    title: str | None
    updated_at: datetime
    snippet: str | None = None
    """In search results: a bit of the conversation around the match (`None` if only the title matched)."""


class ConversationDetail(ConversationSummary):
    """A whole conversation, ready for the UI to display and continue."""

    messages: list[dict]
    """The messages in the AI SDK's UIMessage format."""

    entry_id: str | None
    """The last stored message, sent back with the next turn so a stale tab can't overwrite newer messages."""


class ModelsResponse(BaseModel):
    default: str
    """The model used when nobody picks another one (`MODEL_NAME`)."""

    models: list[str]
    """The models the UI offers, the default first."""


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


def _summary(record: ConversationRecord) -> ConversationSummary:
    return ConversationSummary(id=record.conversation_id, title=record.title, updated_at=record.updated_at)


def create_app(
    agent: AbstractAgent | None = None,
    store: ConversationStore | None = None,
    settings: Settings | None = None,
    catalog: ModelCatalog | None = None,
) -> FastAPI:
    """Build the app. Anything not passed is built from the environment (see `Settings`)."""
    settings = settings or Settings.from_env()
    chat_agent = agent if agent is not None else resolve_agent(settings)
    conversations = store if store is not None else SqliteConversationStore(settings.nerve_db_path)
    models = catalog if catalog is not None else ModelCatalog(settings)

    app = FastAPI(title="Nerve", version=__version__)

    def scope_of(request: Request) -> str:
        """Who owns the conversations of this request."""
        if settings.nerve_user_header is None:
            return LOCAL_SCOPE
        user = request.headers.get(settings.nerve_user_header, "").strip()
        if not user:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No signed-in user on this request.")
        return f"user:{user}"

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Used by Docker to check that the backend is up."""
        return {"status": "ok"}

    @app.post("/chat")
    async def chat(request: Request) -> Response:
        """Run the agent on the user's new message and stream the answer (Vercel AI format).

        The conversation named by the request's chat `id` is loaded from the store and saved after the run.
        A `model` field in the body runs this turn on another model of the same server.
        """
        scope = scope_of(request)
        model = await _requested_model(request)
        if model is not None and model != settings.model_name and not await models.is_allowed(model):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown model: {model!r}.")
        response = await VercelAIAdapter.dispatch_request(
            request,
            agent=chat_agent,
            sdk_version=SDK_VERSION,
            conversation_store=conversations,
            conversation_scope=scope,
            # The default model is the agent's own: only override it when someone picked another one.
            model=model_from_settings(settings, model) if model and model != settings.model_name else None,
        )
        # "no-transform" stops the Next.js proxy from gzipping this response.
        # Gzip waits for the whole answer before sending it, so without this
        # the text would appear all at once instead of word by word.
        response.headers["Cache-Control"] = "no-cache, no-transform"
        return response

    @app.get("/models")
    async def list_models() -> ModelsResponse:
        """The models people can pick: those the model server lists, or `NERVE_MODELS`."""
        result = await models.list()
        return ModelsResponse(default=result.default, models=result.models)

    @app.get("/conversations")
    async def list_conversations(
        request: Request, q: str | None = None, limit: int = 100
    ) -> list[ConversationSummary]:
        """The user's conversations, most recent first.

        With `q`, only those whose title or messages contain it, each with a snippet around the match.
        """
        scope = scope_of(request)
        limit = max(1, min(limit, 500))
        if q and q.strip():
            if not isinstance(conversations, SqliteConversationStore):
                raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "This conversation store cannot search.")
            results = await conversations.search(q, scope=scope, limit=limit)
            return [_summary(r.record).model_copy(update={"snippet": r.snippet}) for r in results]
        records = await conversations.list_conversations(scope=scope, limit=limit)
        return [_summary(record) for record in records]

    @app.get("/conversations/{conversation_id}")
    async def get_conversation(conversation_id: str, request: Request) -> ConversationDetail:
        """A conversation's messages, to show it again and continue it."""
        scope = scope_of(request)
        record = await _owned_record(conversations, conversation_id, scope)
        entries = await conversations.load_entries(conversation_id, scope=scope) or []
        messages = VercelAIAdapter.dump_messages(
            [entry.message for entry in entries], sdk_version=SDK_VERSION
        )
        return ConversationDetail(
            **_summary(record).model_dump(),
            messages=[m.model_dump(mode="json", by_alias=True, exclude_none=True) for m in messages],
            entry_id=entries[-1].id if entries else None,
        )

    @app.patch("/conversations/{conversation_id}")
    async def rename_conversation(
        conversation_id: str, update: ConversationUpdate, request: Request
    ) -> ConversationSummary:
        """Rename a conversation."""
        scope = scope_of(request)
        await _owned_record(conversations, conversation_id, scope)
        record = await conversations.update(conversation_id, title=update.title.strip(), scope=scope)
        return _summary(record)

    @app.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_conversation(conversation_id: str, request: Request) -> None:
        """Delete a conversation and its messages."""
        scope = scope_of(request)
        await _owned_record(conversations, conversation_id, scope)
        await conversations.delete(conversation_id, scope=scope)

    return app


async def _requested_model(request: Request) -> str | None:
    """The `model` field of the chat request's body, if any. (Starlette keeps the body for the adapter.)"""
    try:
        body = json.loads(await request.body())
    except ValueError:
        return None  # the adapter answers malformed requests itself
    model = body.get("model") if isinstance(body, dict) else None
    return model if isinstance(model, str) and model.strip() else None


async def _owned_record(store: ConversationStore, conversation_id: str, scope: str) -> ConversationRecord:
    """The conversation's record, or 404 if it doesn't exist or belongs to someone else."""
    record = await store.read_record(conversation_id)
    if record is None or record.scope != scope:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    return record


app = create_app()
