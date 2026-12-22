"""Conversations saved in a SQLite file, so they survive restarts, can be listed in the sidebar and searched.

`SqliteConversationStore` implements the storage primitives of Pydantic AI's `ConversationStore`;
Pydantic AI does the rest (working out which messages are new, branches, conflicts between tabs).
It also gives each conversation a title, taken from its first user message unless one was set, and keeps
the text of each conversation in a search table.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import re
import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter
from pydantic_ai import messages as _messages
from pydantic_ai.conversation import Conversation
from pydantic_ai.conversation_store import (
    ConversationConflict,
    ConversationDetails,
    ConversationEntry,
    ConversationRecord,
    ConversationStore,
)
from pydantic_ai.run import AgentRunResult

TITLE_MAX_LENGTH = 60
SNIPPET_LENGTH = 120
SCHEMA_VERSION = 2
"""Bumped when the tables change; `_migrate` brings older files up to date."""

_record_adapter = TypeAdapter(ConversationRecord)
_entry_adapter = TypeAdapter(ConversationEntry)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    scope TEXT,
    revision TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    title TEXT,
    metadata TEXT,
    record TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS conversations_by_scope ON conversations (scope, updated_at DESC);
CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    entry TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS search_text (
    conversation_id TEXT PRIMARY KEY REFERENCES conversations (conversation_id) ON DELETE CASCADE,
    body TEXT NOT NULL
);
"""


@dataclasses.dataclass(frozen=True)
class SearchResult:
    record: ConversationRecord
    snippet: str | None
    """A bit of the conversation around the first match, or `None` when only the title matched."""


class SqliteConversationStore(ConversationStore):
    """A `ConversationStore` in one SQLite file.

    Records and entries are stored as JSON. Deleting a conversation also deletes the messages
    no other conversation uses, so a deleted conversation's text does not linger in the file.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._lock = threading.Lock()  # one writer at a time inside this process
        with self._lock, self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(_SCHEMA)
            self._migrate(db)

    # --- Titles -------------------------------------------------------------------------------

    async def save(
        self, conversation: Conversation | AgentRunResult[Any], *, scope: str | None = None
    ) -> list[ConversationEntry]:
        """Save as usual, update the search text, and title the conversation if it has no title yet."""
        entries = await super().save(conversation, scope=scope)
        saved = conversation if isinstance(conversation, Conversation) else conversation.conversation
        conversation_id = saved.conversation_id
        if conversation_id:
            await asyncio.to_thread(self._write_search_text_sync, conversation_id, text_of(saved.messages))
        title = title_from_messages(saved.messages)
        if title and conversation_id:
            record = await self.read_record(conversation_id)
            if record is not None and record.title is None:
                # If someone titled it in the meantime, keep their title.
                with contextlib.suppress(ConversationConflict):
                    await self.update(conversation_id, title=title, expected_title=None, scope=scope)
        return entries

    # --- Search -------------------------------------------------------------------------------

    async def search(self, query: str, *, scope: str | None = None, limit: int = 50) -> list[SearchResult]:
        """Conversations whose title or messages contain `query`, most recent first.

        Case and accents' case are ignored ("élève" finds "Élève"); the words must appear as typed.
        """
        return await asyncio.to_thread(self._search_sync, query, scope, limit)

    # --- Storage primitives -------------------------------------------------------------------

    async def read_record(self, conversation_id: str) -> ConversationRecord | None:
        return await asyncio.to_thread(self._read_record_sync, conversation_id)

    async def read_records(
        self, *, scope: str | None = None, limit: int | None = None
    ) -> Sequence[ConversationRecord]:
        return await asyncio.to_thread(self._read_records_sync, scope, limit)

    async def write_record(
        self,
        record: ConversationRecord,
        *,
        new_entries: Sequence[ConversationEntry] = (),
        expected_revision: str | None,
    ) -> None:
        await asyncio.to_thread(self._write_record_sync, record, new_entries, expected_revision)

    async def write_details(
        self,
        conversation_id: str,
        details: ConversationDetails,
        *,
        expected_revision: str,
        expected: ConversationDetails | None = None,
    ) -> ConversationRecord:
        return await asyncio.to_thread(
            self._write_details_sync, conversation_id, details, expected_revision, expected or {}
        )

    async def delete_record(self, conversation_id: str, *, expected_revision: str) -> None:
        await asyncio.to_thread(self._delete_record_sync, conversation_id, expected_revision)

    async def read_entry(self, entry_id: str) -> ConversationEntry:
        return await asyncio.to_thread(self._read_entry_sync, entry_id)

    async def read_history(self, head_id: str | None, *, limit: int | None = None) -> list[ConversationEntry]:
        """The whole history in one query, instead of one query per message."""
        return await asyncio.to_thread(self._read_history_sync, head_id, limit)

    # --- SQLite (runs in a worker thread) -----------------------------------------------------

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            # SQLite's own lower() only knows ASCII: casefold handles accents and other scripts.
            db.create_function("casefold", 1, _casefold, deterministic=True)
            yield db
        finally:
            db.close()

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        """A write transaction, taken before reading so checks and writes happen as one step."""
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")

    def _read_record_sync(self, conversation_id: str) -> ConversationRecord | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT record, title, metadata FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        return _record_from_row(row) if row else None

    def _read_records_sync(self, scope: str | None, limit: int | None) -> list[ConversationRecord]:
        query = "SELECT record, title, metadata FROM conversations"
        params: list[Any] = []
        if scope is not None:
            query += " WHERE scope = ?"
            params.append(scope)
        query += " ORDER BY updated_at DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        with self._connect() as db:
            return [_record_from_row(row) for row in db.execute(query, params)]

    def _write_record_sync(
        self,
        record: ConversationRecord,
        new_entries: Sequence[ConversationEntry],
        expected_revision: str | None,
    ) -> None:
        with self._write() as db:
            row = db.execute(
                "SELECT revision FROM conversations WHERE conversation_id = ?", (record.conversation_id,)
            ).fetchone()
            if (row[0] if row else None) != expected_revision:
                raise ConversationConflict(record.conversation_id)
            new_ids = {entry.id for entry in new_entries}
            if record.head_id is not None and record.head_id not in new_ids:
                exists = db.execute("SELECT 1 FROM entries WHERE id = ?", (record.head_id,)).fetchone()
                if not exists:
                    raise ConversationConflict(record.conversation_id)
            db.executemany(
                "INSERT OR IGNORE INTO entries (id, parent_id, entry) VALUES (?, ?, ?)",
                [(e.id, e.parent_id, _entry_adapter.dump_json(e).decode()) for e in new_entries],
            )
            # Title and metadata are only changed by write_details: a save keeps the stored ones.
            db.execute(
                """
                INSERT INTO conversations (conversation_id, scope, revision, updated_at, record)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (conversation_id) DO UPDATE SET
                    scope = excluded.scope,
                    revision = excluded.revision,
                    updated_at = excluded.updated_at,
                    record = excluded.record
                """,
                (
                    record.conversation_id,
                    record.scope,
                    record.revision,
                    record.updated_at.isoformat(),
                    _dump_record(record),
                ),
            )

    def _write_details_sync(
        self,
        conversation_id: str,
        details: ConversationDetails,
        expected_revision: str,
        expected: ConversationDetails,
    ) -> ConversationRecord:
        with self._write() as db:
            row = db.execute(
                "SELECT record, title, metadata, revision FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None or row[3] != expected_revision:
                raise ConversationConflict(conversation_id)
            current = _record_from_row(row[:3])
            if any(getattr(current, key) != value for key, value in expected.items()):
                raise ConversationConflict(conversation_id)
            if "title" in details:
                current.title = details["title"]
            if "metadata" in details:
                current.metadata = details["metadata"]
            db.execute(
                "UPDATE conversations SET title = ?, metadata = ? WHERE conversation_id = ?",
                (current.title, _dump_metadata(current.metadata), conversation_id),
            )
            return current

    def _delete_record_sync(self, conversation_id: str, expected_revision: str) -> None:
        with self._write() as db:
            deleted = db.execute(
                "DELETE FROM conversations WHERE conversation_id = ? AND revision = ?",
                (conversation_id, expected_revision),
            ).rowcount
            if not deleted:
                raise ConversationConflict(conversation_id)
            # Delete the messages that no remaining conversation (or one of its branches) reaches.
            roots: list[str] = []
            for (record_json,) in db.execute("SELECT record FROM conversations"):
                data = json.loads(record_json)
                roots.extend(
                    entry_id for entry_id in [data.get("head_id"), *data.get("branches", [])] if entry_id
                )
            db.execute("CREATE TEMP TABLE IF NOT EXISTS roots (id TEXT PRIMARY KEY)")
            db.execute("DELETE FROM roots")
            db.executemany("INSERT OR IGNORE INTO roots (id) VALUES (?)", [(r,) for r in roots])
            db.execute(
                """
                WITH RECURSIVE reachable(id) AS (
                    SELECT id FROM roots
                    UNION
                    SELECT entries.parent_id FROM entries JOIN reachable ON entries.id = reachable.id
                    WHERE entries.parent_id IS NOT NULL
                )
                DELETE FROM entries WHERE id NOT IN (SELECT id FROM reachable)
                """
            )
            db.execute("DROP TABLE roots")

    def _migrate(self, db: sqlite3.Connection) -> None:
        """Bring a file made by an older version up to date. Runs once per file, at startup."""
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version < 2:
            # Version 2 added search_text: fill it for the conversations saved before.
            for conversation_id, record_json in db.execute(
                "SELECT conversation_id, record FROM conversations WHERE conversation_id NOT IN "
                "(SELECT conversation_id FROM search_text)"
            ).fetchall():
                head_id = json.loads(record_json).get("head_id")
                try:
                    entries = self._history_rows(db, head_id, None)
                except LookupError:
                    continue
                messages = [_entry_adapter.validate_json(entry).message for entry, _ in entries]
                db.execute(
                    "INSERT OR REPLACE INTO search_text (conversation_id, body) VALUES (?, ?)",
                    (conversation_id, text_of(messages)),
                )
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def _write_search_text_sync(self, conversation_id: str, body: str) -> None:
        with self._write() as db:
            exists = db.execute(
                "SELECT 1 FROM conversations WHERE conversation_id = ?", (conversation_id,)
            ).fetchone()
            if exists:
                db.execute(
                    "INSERT OR REPLACE INTO search_text (conversation_id, body) VALUES (?, ?)",
                    (conversation_id, body),
                )

    def _search_sync(self, query: str, scope: str | None, limit: int) -> list[SearchResult]:
        query = " ".join(query.split())
        if not query:
            return []
        pattern = "%" + re.sub(r"([\\%_])", r"\\\1", _casefold(query)) + "%"
        sql = """
            SELECT c.record, c.title, c.metadata, s.body
            FROM conversations c LEFT JOIN search_text s USING (conversation_id)
            WHERE (casefold(c.title) LIKE :pattern ESCAPE '\\' OR casefold(s.body) LIKE :pattern ESCAPE '\\')
        """
        params: dict[str, Any] = {"pattern": pattern, "limit": limit}
        if scope is not None:
            sql += " AND c.scope = :scope"
            params["scope"] = scope
        sql += " ORDER BY c.updated_at DESC LIMIT :limit"
        with self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        return [SearchResult(_record_from_row(row[:3]), _snippet(row[3] or "", query)) for row in rows]

    def _read_entry_sync(self, entry_id: str) -> ConversationEntry:
        with self._connect() as db:
            row = db.execute("SELECT entry FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise LookupError(entry_id)
        return _entry_adapter.validate_json(row[0])

    def _read_history_sync(self, head_id: str | None, limit: int | None) -> list[ConversationEntry]:
        if head_id is None:
            return []
        with self._connect() as db:
            rows = self._history_rows(db, head_id, limit)
        if limit == 0:
            return []
        if not rows:
            raise LookupError(head_id)
        # A history that stops early (not at the first message, and not cut by `limit`) lost an entry.
        if rows[0][1] is not None and (limit is None or len(rows) < limit):
            raise LookupError(rows[0][1])
        return [_entry_adapter.validate_json(entry) for entry, _ in rows]

    @staticmethod
    def _history_rows(
        db: sqlite3.Connection, head_id: str | None, limit: int | None
    ) -> list[tuple[str, str | None]]:
        """(entry JSON, parent id) from the first message to `head_id`, at most `limit` of the last ones."""
        if head_id is None:
            return []
        return db.execute(
            """
                WITH RECURSIVE history(id, parent_id, entry, depth) AS (
                    SELECT id, parent_id, entry, 0 FROM entries WHERE id = ?
                    UNION ALL
                    SELECT e.id, e.parent_id, e.entry, h.depth + 1
                    FROM entries e JOIN history h ON e.id = h.parent_id
                    WHERE ? IS NULL OR h.depth + 1 < ?
                )
                SELECT entry, parent_id FROM history ORDER BY depth DESC
                """,
            (head_id, limit, limit),
        ).fetchall()


def text_of(messages: Sequence[_messages.ModelMessage]) -> str:
    """What the user and the agent wrote, one message per line: the text the search looks in."""
    lines: list[str] = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, _messages.UserPromptPart):
                content = (
                    part.content
                    if isinstance(part.content, str)
                    else " ".join(item for item in part.content if isinstance(item, str))
                )
                lines.append(content)
            elif isinstance(part, _messages.TextPart):
                lines.append(part.content)
    return "\n".join(" ".join(line.split()) for line in lines if line.strip())


def title_from_messages(messages: Sequence[_messages.ModelMessage]) -> str | None:
    """A short title from the first thing the user wrote, or `None` if there is no text yet."""
    for message in messages:
        if isinstance(message, _messages.ModelRequest):
            for part in message.parts:
                if isinstance(part, _messages.UserPromptPart):
                    text = (
                        part.content
                        if isinstance(part.content, str)
                        else " ".join(item for item in part.content if isinstance(item, str))
                    )
                    text = " ".join(text.split())
                    if text:
                        if len(text) <= TITLE_MAX_LENGTH:
                            return text
                        return text[: TITLE_MAX_LENGTH - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return None


def _casefold(text: str | None) -> str | None:
    return None if text is None else text.casefold()


def _snippet(body: str, query: str) -> str | None:
    """About SNIPPET_LENGTH characters of `body` around the first match of `query`, or `None` if none."""
    match = re.search(re.escape(query), body, re.IGNORECASE)
    if match is None:
        return None
    start = max(0, match.start() - SNIPPET_LENGTH // 3)
    end = min(len(body), start + SNIPPET_LENGTH)
    start = max(0, end - SNIPPET_LENGTH)
    text = body[start:end].replace("\n", " ")
    return ("…" if start > 0 else "") + text.strip() + ("…" if end < len(body) else "")


def _dump_record(record: ConversationRecord) -> str:
    # Title and metadata live in their own columns; keep them out of the JSON blob.
    return _record_adapter.dump_json(dataclasses.replace(record, title=None, metadata=None)).decode()


def _dump_metadata(metadata: dict[str, Any] | None) -> str | None:
    return None if metadata is None else json.dumps(metadata)


def _record_from_row(row: Sequence[Any]) -> ConversationRecord:
    record_json, title, metadata = row
    record = _record_adapter.validate_json(record_json)
    record.title = title
    record.metadata = None if metadata is None else json.loads(metadata)
    return record
