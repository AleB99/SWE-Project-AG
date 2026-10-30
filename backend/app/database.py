from __future__ import annotations

import os
import secrets
import sqlite3
from pathlib import Path

from app.models import Question, Session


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
                    join_code TEXT NOT NULL UNIQUE
                );
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    votes INTEGER NOT NULL DEFAULT 0,
                    answered INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                """
            )

    @staticmethod
    def _question_from_row(row: sqlite3.Row) -> Question:
        return Question(
            id=row["id"], session_id=row["session_id"], text=row["text"],
            votes=row["votes"], answered=bool(row["answered"]),
        )

    def _session_from_row(self, connection: sqlite3.Connection, row: sqlite3.Row) -> Session:
        questions = connection.execute(
            "SELECT * FROM questions WHERE session_id = ? ORDER BY id", (row["id"],)
        ).fetchall()
        return Session(
            id=row["id"], title=row["title"], join_code=row["join_code"],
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

    def get_questions(self, session_id: int) -> list[Question] | None:
        with self._connect() as connection:
            if not connection.execute(
                "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
            ).fetchone():
                return None
            rows = connection.execute(
                "SELECT * FROM questions WHERE session_id = ? ORDER BY votes DESC, id ASC",
                (session_id,),
            ).fetchall()
            return [self._question_from_row(row) for row in rows]

    def vote_question(self, session_id: int, question_id: int) -> Question | None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE questions SET votes = votes + 1 WHERE id = ? AND session_id = ?",
                (question_id, session_id),
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ? AND session_id = ?",
                (question_id, session_id),
            ).fetchone()
            return self._question_from_row(row) if row else None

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

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM questions")
            connection.execute("DELETE FROM sessions")
            connection.execute(
                "DELETE FROM sqlite_sequence WHERE name IN ('sessions', 'questions')"
            )


store = SQLiteStore()
