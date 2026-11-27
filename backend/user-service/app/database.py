"""The user service's own SQLite database: anonymous `users` and the events they are in.

`participants.session_id` points to an event in the event service's database, so it is
a plain number here, not a foreign key; `participants.user_id` is a real foreign key.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.models import ParticipantCount, User

# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(
    os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "users.db")
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class UserStore:
    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    last_seen TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS participants (
                    session_id INTEGER NOT NULL,
                    user_id TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    PRIMARY KEY (session_id, user_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def is_participant(self, session_id: int, user_id: str) -> bool:
        with self._connect() as connection:
            return connection.execute(
                "SELECT 1 FROM participants WHERE session_id = ? AND user_id = ?",
                (session_id, user_id),
            ).fetchone() is not None

    def touch(self, session_id: int, user_id: str) -> None:
        """This user has the event open right now. Creates the user on first sight."""
        seen = now()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO users (id, created_at, last_seen) VALUES (?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET last_seen = excluded.last_seen
                """,
                (user_id, seen, seen),
            )
            connection.execute(
                """
                INSERT INTO participants (session_id, user_id, last_seen) VALUES (?, ?, ?)
                ON CONFLICT (session_id, user_id) DO UPDATE SET last_seen = excluded.last_seen
                """,
                (session_id, user_id, seen),
            )

    def leave(self, session_id: int, user_id: str) -> None:
        """Count this user as offline in this event right away. The user itself stays."""
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM participants WHERE session_id = ? AND user_id = ?", (session_id, user_id)
            )

    def count_online(self, session_id: int, online_since: datetime) -> ParticipantCount:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS online FROM participants WHERE session_id = ? AND last_seen >= ?",
                (session_id, online_since.astimezone(timezone.utc).isoformat()),
            ).fetchone()
            return ParticipantCount(online=row["online"])

    def get_user(self, user_id: str) -> User | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return User(**dict(row)) if row else None

    def delete_for_session(self, session_id: int) -> int:
        """Remove everyone from a deleted event. Returns how many participants."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM participants WHERE session_id = ?", (session_id,))
            return cursor.rowcount

    def session_ids(self) -> list[int]:
        """The events that have participants here."""
        with self._connect() as connection:
            return [row[0] for row in connection.execute("SELECT DISTINCT session_id FROM participants")]

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM users")  # participants go with them


store = UserStore()
