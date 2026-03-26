"""SQLite-backed persistent long-term memory."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


class LongTermMemory:
    """Persistent key-value store backed by SQLite.

    Stores key-value pairs with metadata and timestamps.
    Supports search by key pattern and metadata filters.
    """

    def __init__(self, db_path: str = "agent_memory.db") -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                access_count INTEGER DEFAULT 0
            )
        """)
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_memories_updated
            ON memories(updated_at)
        """)
        self._conn.commit()

    def store(self, key: str, value: str, metadata: dict[str, Any] | None = None) -> None:
        """Store or update a key-value pair."""
        now = datetime.now(timezone.utc).isoformat()
        meta_json = json.dumps(metadata or {})
        self._conn.execute(
            """
            INSERT INTO memories (key, value, metadata, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                metadata = excluded.metadata,
                updated_at = excluded.updated_at
            """,
            (key, value, meta_json, now, now),
        )
        self._conn.commit()

    def retrieve(self, key: str) -> Optional[dict[str, Any]]:
        """Retrieve a value by key. Returns None if not found."""
        row = self._conn.execute(
            "SELECT * FROM memories WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        # Increment access count
        self._conn.execute(
            "UPDATE memories SET access_count = access_count + 1 WHERE key = ?",
            (key,),
        )
        self._conn.commit()
        return self._row_to_dict(row)

    def search_by_key(self, pattern: str) -> list[dict[str, Any]]:
        """Search memories by key pattern (SQL LIKE pattern, use % for wildcards)."""
        rows = self._conn.execute(
            "SELECT * FROM memories WHERE key LIKE ? ORDER BY updated_at DESC",
            (pattern,),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def search_by_metadata(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        """Search memories where metadata contains all specified key-value pairs."""
        rows = self._conn.execute(
            "SELECT * FROM memories ORDER BY updated_at DESC"
        ).fetchall()
        results = []
        for row in rows:
            meta = json.loads(row["metadata"])
            if all(meta.get(k) == v for k, v in filters.items()):
                results.append(self._row_to_dict(row))
        return results

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        """List the most recently updated memories."""
        rows = self._conn.execute(
            "SELECT * FROM memories ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete(self, key: str) -> bool:
        """Delete a memory by key. Returns True if deleted."""
        cursor = self._conn.execute("DELETE FROM memories WHERE key = ?", (key,))
        self._conn.commit()
        return cursor.rowcount > 0

    def clear(self) -> None:
        """Delete all memories."""
        self._conn.execute("DELETE FROM memories")
        self._conn.commit()

    def count(self) -> int:
        """Return total number of stored memories."""
        row = self._conn.execute("SELECT COUNT(*) FROM memories").fetchone()
        return row[0]

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "key": row["key"],
            "value": row["value"],
            "metadata": json.loads(row["metadata"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "access_count": row["access_count"],
        }

    def __del__(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
