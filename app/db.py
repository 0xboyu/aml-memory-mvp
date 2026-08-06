from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .schemas import AddRequest
from .text import make_search_text


@dataclass(frozen=True)
class MemoryRow:
    id: str
    content: str
    role: str
    occurred_at: int | None
    created_at: str
    search_text: str
    fts_rank: float


class MemoryDatabase:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=60, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=60000")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=NORMAL;

                CREATE TABLE IF NOT EXISTS requests (
                    request_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    ordinal INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    occurred_at INTEGER,
                    created_at TEXT NOT NULL,
                    search_text TEXT NOT NULL,
                    UNIQUE(request_id, ordinal),
                    FOREIGN KEY(request_id) REFERENCES requests(request_id)
                );

                CREATE INDEX IF NOT EXISTS idx_memories_user_time
                    ON memories(user_id, occurred_at, ordinal);

                CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                    id UNINDEXED,
                    user_id UNINDEXED,
                    content,
                    search_text,
                    tokenize='unicode61 remove_diacritics 2'
                );
                """
            )

    def add(self, request: AddRequest, annotations: list[str]) -> None:
        created_at = datetime.now(timezone.utc).isoformat()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT user_id, session_id FROM requests WHERE request_id = ?",
                (request.request_id,),
            ).fetchone()
            if existing:
                if existing["user_id"] != request.user_id or existing["session_id"] != request.session_id:
                    raise ValueError("request_id was already used with a different scope")
                connection.execute("COMMIT")
                return

            connection.execute(
                "INSERT INTO requests(request_id, user_id, session_id, created_at) VALUES (?, ?, ?, ?)",
                (request.request_id, request.user_id, request.session_id, created_at),
            )
            for ordinal, message in enumerate(request.messages):
                digest = hashlib.sha256(f"{request.request_id}:{ordinal}".encode()).hexdigest()[:24]
                memory_id = f"mem_{digest}"
                annotation = annotations[ordinal] if ordinal < len(annotations) else ""
                search_text = make_search_text(message.content, annotation)
                connection.execute(
                    """
                    INSERT INTO memories(
                        id, user_id, session_id, request_id, ordinal, role, content,
                        occurred_at, created_at, search_text
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        memory_id,
                        request.user_id,
                        request.session_id,
                        request.request_id,
                        ordinal,
                        message.role,
                        message.content,
                        message.timestamp,
                        created_at,
                        search_text,
                    ),
                )
                connection.execute(
                    "INSERT INTO memory_fts(id, user_id, content, search_text) VALUES (?, ?, ?, ?)",
                    (memory_id, request.user_id, message.content, search_text),
                )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def search(self, user_id: str, query: str, limit: int) -> list[MemoryRow]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT m.id, m.content, m.role, m.occurred_at, m.created_at,
                       m.search_text, bm25(memory_fts, 0.0, 0.0, 1.0, 2.0) AS fts_rank
                FROM memory_fts
                JOIN memories AS m ON m.id = memory_fts.id
                WHERE memory_fts MATCH ? AND memory_fts.user_id = ?
                ORDER BY fts_rank ASC
                LIMIT ?
                """,
                (query, user_id, limit),
            ).fetchall()
        return [MemoryRow(**dict(row)) for row in rows]

    def recent(self, user_id: str, limit: int) -> list[MemoryRow]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, content, role, occurred_at, created_at, search_text, 1000.0 AS fts_rank
                FROM memories
                WHERE user_id = ?
                ORDER BY COALESCE(occurred_at, 0) DESC, rowid DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [MemoryRow(**dict(row)) for row in rows]
