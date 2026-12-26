"""The event service's own SQLite database: one table, `sessions` (the events)."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.models import Session

# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "events.db"))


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
                    closed_at TEXT,
                    presenter_key_hash TEXT,
                    allow_vote_removal INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            # Databases from before US16 lack the key column. Those events have no presenter.
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(sessions)")}
            if "presenter_key_hash" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN presenter_key_hash TEXT")

            if "owner_id" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN owner_id INTEGER")

            if "allow_vote_removal" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN allow_vote_removal INTEGER NOT NULL DEFAULT 1")

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS session_participants (
                    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    participant_id TEXT NOT NULL,
                    PRIMARY KEY (session_id, participant_id)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _session_from_row(row: sqlite3.Row) -> Session:
        return Session(
            id=row["id"],
            title=row["title"],
            join_code=row["join_code"],
            closed_at=row["closed_at"],
            protected=row["presenter_key_hash"] is not None,
            account_owned=row["owner_id"] is not None,
            allow_vote_removal=bool(row["allow_vote_removal"]),
        )

    def create_session(self, title: str, owner_id: int | None = None) -> tuple[Session, str]:
        """Create an event with a new secret presenter token. Only its hash is stored."""
        presenter_token = secrets.token_hex(32)
        with self._connect() as connection:
            while True:
                join_code = secrets.token_hex(3).upper()
                try:
                    cursor = connection.execute(
                        "INSERT INTO sessions (title, join_code, presenter_key_hash, owner_id) "
                        "VALUES (?, ?, ?, ?)",
                        (title, join_code, hash_key(presenter_token), owner_id),
                    )
                    break
                except sqlite3.IntegrityError:
                    continue  # join code already taken: try another one
            row = connection.execute("SELECT * FROM sessions WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return self._session_from_row(row), presenter_token

    def is_presenter(
        self, session_id: int, presenter_key: str | None, account_id: int | None = None
    ) -> bool | None:
        """Whether the key belongs to this event. None if the event doesn't exist.
        Events without an owner or presenter key cannot be managed."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT presenter_key_hash, owner_id FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        if row["owner_id"] is not None:
            return account_id is not None and row["owner_id"] == account_id
        if row["presenter_key_hash"] is None:
            return False
        return presenter_key is not None and hmac.compare_digest(
            row["presenter_key_hash"], hash_key(presenter_key)
        )

    def list_owned_sessions(self, account_id: int) -> list[Session]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM sessions WHERE owner_id = ? ORDER BY id", (account_id,)
            ).fetchall()
            return [self._session_from_row(row) for row in rows]

    def list_sessions(self) -> list[Session]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM sessions ORDER BY id").fetchall()
            return [self._session_from_row(row) for row in rows]

    def get_session(self, session_id: int) -> Session | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return self._session_from_row(row) if row else None

    def get_session_by_code(self, join_code: str) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE join_code = ? COLLATE NOCASE", (join_code.strip(),)
            ).fetchone()
            return self._session_from_row(row) if row else None

    def record_join(self, session_id: int, participant_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO session_participants (session_id, participant_id) "
                "SELECT id, ? FROM sessions WHERE id = ? AND closed_at IS NULL "
                "ON CONFLICT(session_id, participant_id) DO NOTHING",
                (participant_id, session_id),
            )

    def participant_count(self, session_id: int) -> int:
        with self._connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM session_participants WHERE session_id = ?", (session_id,)
            ).fetchone()[0]

    def rename(self, session_id: int, title: str) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "UPDATE sessions SET title = ? WHERE id = ? RETURNING *", (title, session_id)
            ).fetchone()
            return self._session_from_row(row) if row else None

    def set_vote_removal(self, session_id: int, allowed: bool) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "UPDATE sessions SET allow_vote_removal = ? WHERE id = ? RETURNING *",
                (allowed, session_id),
            ).fetchone()
            return self._session_from_row(row) if row else None

    def set_closed(self, session_id: int, closed: bool) -> Session | None:
        """Close or reopen a session. Closing an already closed one keeps its timestamp."""
        with self._connect() as connection:
            if closed:
                now = datetime.now(UTC).isoformat()
                connection.execute(
                    "UPDATE sessions SET closed_at = COALESCE(closed_at, ?) WHERE id = ?",
                    (now, session_id),
                )
            else:
                connection.execute("UPDATE sessions SET closed_at = NULL WHERE id = ?", (session_id,))
            row = connection.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return self._session_from_row(row) if row else None

    def delete_session(self, session_id: int) -> bool:
        """Delete a session. Returns False if it didn't exist."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0

    def delete_closed_before(self, cutoff: datetime) -> list[int]:
        """Delete sessions closed before `cutoff`. Returns their IDs."""
        cutoff_text = cutoff.astimezone(UTC).isoformat()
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


def hash_key(presenter_key: str) -> str:
    return hashlib.sha256(presenter_key.encode()).hexdigest()


store = EventStore()
