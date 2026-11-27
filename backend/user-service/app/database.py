"""The user service's own SQLite database: `participants`, who is in which event.

`session_id` points to an event in the event service's database, so it is a plain
number here, not a foreign key. `participant_id` is the anonymous ID the browser made.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.models import ParticipantCount

# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(
    os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "users.db")
)


class ParticipantStore:
    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
            if "users" in tables:
                # Databases from the first version had a users table that participants
                # pointed to. Presence data is only valid for seconds, so start fresh.
                connection.executescript("DROP TABLE IF EXISTS participants; DROP TABLE users;")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS participants (
                    session_id INTEGER NOT NULL,
                    participant_id TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    PRIMARY KEY (session_id, participant_id)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def is_participant(self, session_id: int, participant_id: str) -> bool:
        with self._connect() as connection:
            return connection.execute(
                "SELECT 1 FROM participants WHERE session_id = ? AND participant_id = ?",
                (session_id, participant_id),
            ).fetchone() is not None

    def touch(self, session_id: int, participant_id: str) -> None:
        """This participant has the event open right now."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO participants (session_id, participant_id, last_seen) VALUES (?, ?, ?)
                ON CONFLICT (session_id, participant_id) DO UPDATE SET last_seen = excluded.last_seen
                """,
                (session_id, participant_id, datetime.now(timezone.utc).isoformat()),
            )

    def leave(self, session_id: int, participant_id: str) -> None:
        """Count this participant as offline in this event right away."""
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM participants WHERE session_id = ? AND participant_id = ?",
                (session_id, participant_id),
            )

    def count_online(self, session_id: int, online_since: datetime) -> ParticipantCount:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS online FROM participants WHERE session_id = ? AND last_seen >= ?",
                (session_id, online_since.astimezone(timezone.utc).isoformat()),
            ).fetchone()
            return ParticipantCount(online=row["online"])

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
            connection.execute("DELETE FROM participants")


store = ParticipantStore()
