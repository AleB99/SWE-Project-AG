from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.models import ParticipantCount, Question, Session


# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(
    os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "liveqa.db")
)


class SQLiteStore:
    """SQLite-backed data store for live sessions and questions."""

    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    join_code TEXT NOT NULL UNIQUE,
                    closed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    votes INTEGER NOT NULL DEFAULT 0,
                    answered INTEGER NOT NULL DEFAULT 0,
                    category TEXT,
                    flagged INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS participants (
                    session_id INTEGER NOT NULL,
                    participant_id TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    PRIMARY KEY (session_id, participant_id),
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS votes (
                    question_id INTEGER NOT NULL,
                    participant_id TEXT NOT NULL,
                    PRIMARY KEY (question_id, participant_id),
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                );
                """
            )
            # Databases created before events could be closed lack this column.
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(sessions)")}
            if "closed_at" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN closed_at TEXT")
            # ...and databases created before AI categories lack this one.
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(questions)")}
            if "category" not in columns:
                connection.execute("ALTER TABLE questions ADD COLUMN category TEXT")
            # ...and databases created before AI flags lack this one.
            if "flagged" not in columns:
                connection.execute(
                    "ALTER TABLE questions ADD COLUMN flagged INTEGER NOT NULL DEFAULT 0"
                )

    @staticmethod
    def _question_from_row(row: sqlite3.Row) -> Question:
        return Question(
            id=row["id"], session_id=row["session_id"], text=row["text"],
            votes=row["votes"], answered=bool(row["answered"]), category=row["category"],
            flagged=bool(row["flagged"]),
            has_voted="has_voted" in row.keys() and bool(row["has_voted"]),
        )

    def _session_from_row(self, connection: sqlite3.Connection, row: sqlite3.Row) -> Session:
        questions = connection.execute(
            "SELECT * FROM questions WHERE session_id = ? ORDER BY id", (row["id"],)
        ).fetchall()
        return Session(
            id=row["id"], title=row["title"], join_code=row["join_code"],
            closed_at=row["closed_at"],
            questions={q["id"]: self._question_from_row(q) for q in questions},
        )

    def create_session(self, title: str) -> Session:
        with self._connect() as connection:
            while True:
                join_code = secrets.token_hex(3).upper()
                try:
                    cursor = connection.execute(
                        "INSERT INTO sessions (title, join_code) VALUES (?, ?)",
                        (title, join_code),
                    )
                    break
                except sqlite3.IntegrityError:
                    continue
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._session_from_row(connection, row)

    def list_sessions(self) -> list[Session]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM sessions ORDER BY id").fetchall()
            return [self._session_from_row(connection, row) for row in rows]

    def get_session(self, session_id: int) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            return self._session_from_row(connection, row) if row else None

    def get_session_by_code(self, join_code: str) -> Session | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE join_code = ? COLLATE NOCASE",
                (join_code.strip(),),
            ).fetchone()
            return self._session_from_row(connection, row) if row else None

    def add_question(self, session_id: int, text: str) -> Question | None:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO questions (session_id, text) VALUES (?, ?)",
                (session_id, text),
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._question_from_row(row) if row else None

    def get_questions(
        self, session_id: int, participant_id: str | None = None
    ) -> list[Question] | None:
        """Questions sorted by votes. With a participant_id, marks the ones they voted for."""
        with self._connect() as connection:
            if not connection.execute(
                "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
            ).fetchone():
                return None
            rows = connection.execute(
                """
                SELECT q.*, EXISTS(
                    SELECT 1 FROM votes v
                    WHERE v.question_id = q.id AND v.participant_id = ?
                ) AS has_voted
                FROM questions q
                WHERE q.session_id = ?
                ORDER BY q.votes DESC, q.id ASC
                """,
                (participant_id or "", session_id),
            ).fetchall()
            return [self._question_from_row(row) for row in rows]

    def vote_question(
        self, session_id: int, question_id: int, participant_id: str
    ) -> tuple[Question | None, bool]:
        """Record one participant's vote. Returns (question, counted);
        counted is False when this participant had already voted for it."""
        with self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM questions WHERE id = ? AND session_id = ?",
                (question_id, session_id),
            ).fetchone()
            if not exists:
                return None, False
            cursor = connection.execute(
                "INSERT OR IGNORE INTO votes (question_id, participant_id) VALUES (?, ?)",
                (question_id, participant_id),
            )
            counted = cursor.rowcount == 1
            if counted:
                connection.execute(
                    "UPDATE questions SET votes = votes + 1 WHERE id = ?", (question_id,)
                )
            row = connection.execute(
                "SELECT *, 1 AS has_voted FROM questions WHERE id = ?", (question_id,)
            ).fetchone()
            return self._question_from_row(row), counted

    def mark_question_answered(self, session_id: int, question_id: int, answered: bool) -> Question | None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE questions SET answered = ? WHERE id = ? AND session_id = ?",
                (int(answered), question_id, session_id),
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ? AND session_id = ?",
                (question_id, session_id),
            ).fetchone()
            return self._question_from_row(row) if row else None

    def set_category(self, question_id: int, category: str, flagged: bool = False) -> bool:
        """Save the AI category and flag, unless the question already has a category.
        Returns True if saved."""
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE questions SET category = ?, flagged = ? WHERE id = ? AND category IS NULL",
                (category, int(flagged), question_id),
            )
            return cursor.rowcount == 1

    def touch_participant(self, session_id: int, participant_id: str) -> None:
        """Remember that this participant has the event open right now."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO participants (session_id, participant_id, last_seen) VALUES (?, ?, ?)
                ON CONFLICT (session_id, participant_id) DO UPDATE SET last_seen = excluded.last_seen
                """,
                (session_id, participant_id, now),
            )

    def mark_participant_left(self, session_id: int, participant_id: str) -> None:
        """Count this participant as offline right away."""
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM participants WHERE session_id = ? AND participant_id = ?",
                (session_id, participant_id),
            )

    def count_participants(self, session_id: int, online_since: datetime) -> ParticipantCount:
        """Participants seen since `online_since`."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS online FROM participants
                WHERE last_seen >= ? AND session_id = ?
                """,
                (online_since.astimezone(timezone.utc).isoformat(), session_id),
            ).fetchone()
            return ParticipantCount(online=row["online"])

    def delete_question(self, session_id: int, question_id: int) -> bool:
        """Delete a question and its votes. Returns False if it didn't exist."""
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM questions WHERE id = ? AND session_id = ?",
                (question_id, session_id),
            )
            return cursor.rowcount > 0

    def uncategorized_questions(self) -> list[Question]:
        """Questions still waiting for a category, oldest first."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM questions WHERE category IS NULL ORDER BY id"
            ).fetchall()
            return [self._question_from_row(row) for row in rows]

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
            return self._session_from_row(connection, row) if row else None

    def delete_closed_before(self, cutoff: datetime) -> int:
        """Delete sessions closed before `cutoff`. Returns how many were deleted."""
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE closed_at IS NOT NULL AND closed_at < ?",
                (cutoff.astimezone(timezone.utc).isoformat(),),
            )
            return cursor.rowcount

    def delete_session(self, session_id: int) -> bool:
        """Delete a session and its questions. Returns False if it didn't exist."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM questions")
            connection.execute("DELETE FROM sessions")
            connection.execute(
                "DELETE FROM sqlite_sequence WHERE name IN ('sessions', 'questions')"
            )


store = SQLiteStore()
