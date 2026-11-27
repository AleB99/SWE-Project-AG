"""The event service's own SQLite database: one table, `sessions` (the events)."""
from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.models import Session

# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(
    os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "events.db")
)


class EventStore:
    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    join_code TEXT NOT NULL UNIQUE,
                    closed_at TEXT
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _session_from_row(row: sqlite3.Row) -> Session:
        return Session(
            id=row["id"], title=row["title"], join_code=row["join_code"], closed_at=row["closed_at"]
        )

    def create_session(self, title: str) -> Session:
        with self._connect() as connection:
            while True:
                join_code = secrets.token_hex(3).upper()
                try:
                    cursor = connection.execute(
                        "INSERT INTO sessions (title, join_code) VALUES (?, ?)", (title, join_code)
                    )
                    break
                except sqlite3.IntegrityError:
                    continue  # join code already taken: try another one
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._session_from_row(row)

    def list_sessions(self) -> list[Session]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM sessions ORDER BY id").fetchall()
            return [self._session_from_row(row) for row in rows]

    def get_session(self, session_id: int) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            return self._session_from_row(row) if row else None

    def get_session_by_code(self, join_code: str) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE join_code = ? COLLATE NOCASE", (join_code.strip(),)
            ).fetchone()
            return self._session_from_row(row) if row else None

    def set_closed(self, session_id: int, closed: bool) -> Session | None:
        """Close or reopen a session. Closing an already closed one keeps its timestamp."""
        with self._connect() as connection:
            if closed:
                now = datetime.now(timezone.utc).isoformat()
                connection.execute(
                    "UPDATE sessions SET closed_at = COALESCE(closed_at, ?) WHERE id = ?",
                    (now, session_id),
                )
            else:
                connection.execute(
                    "UPDATE sessions SET closed_at = NULL WHERE id = ?", (session_id,)
                )
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            return self._session_from_row(row) if row else None

    def delete_session(self, session_id: int) -> bool:
        """Delete a session. Returns False if it didn't exist."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0

    def delete_closed_before(self, cutoff: datetime) -> list[int]:
        """Delete sessions closed before `cutoff`. Returns their IDs."""
        cutoff_text = cutoff.astimezone(timezone.utc).isoformat()
        with self._connect() as connection:
            ids = [
                row["id"]
                for row in connection.execute(
                    "SELECT id FROM sessions WHERE closed_at IS NOT NULL AND closed_at < ?",
                    (cutoff_text,),
                )
            ]
            connection.executemany("DELETE FROM sessions WHERE id = ?", [(i,) for i in ids])
            return ids

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions")
            connection.execute("DELETE FROM sqlite_sequence WHERE name = 'sessions'")


store = EventStore()
