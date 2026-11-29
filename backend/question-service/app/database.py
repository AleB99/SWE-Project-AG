"""The question service's own SQLite database: `questions` and their `votes`.

`session_id` points to an event in the event service's database, so it is a plain
number here, not a foreign key; votes are deleted with their question (same database).
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from app.models import Question

# Set LIVEQA_DB_PATH to use a different database file (the tests do this).
DATABASE_PATH = Path(
    os.environ.get("LIVEQA_DB_PATH", Path(__file__).resolve().parent.parent / "questions.db")
)


class QuestionStore:
    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    votes INTEGER NOT NULL DEFAULT 0,
                    answered INTEGER NOT NULL DEFAULT 0,
                    category TEXT,
                    flagged INTEGER NOT NULL DEFAULT 0,
                    category_by_presenter INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS questions_by_session ON questions (session_id);
                CREATE TABLE IF NOT EXISTS votes (
                    question_id INTEGER NOT NULL,
                    participant_id TEXT NOT NULL,
                    PRIMARY KEY (question_id, participant_id),
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                );
                """
            )
            # Databases from before US14 lack this column
            columns = {row[1] for row in connection.execute("PRAGMA table_info(questions)")}
            if "category_by_presenter" not in columns:
                connection.execute(
                    "ALTER TABLE questions ADD COLUMN category_by_presenter INTEGER NOT NULL DEFAULT 0"
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _question_from_row(row: sqlite3.Row) -> Question:
        return Question(
            id=row["id"], session_id=row["session_id"], text=row["text"],
            votes=row["votes"], answered=bool(row["answered"]), category=row["category"],
            flagged=bool(row["flagged"]),
            category_by_presenter=bool(row["category_by_presenter"]),
            has_voted="has_voted" in row.keys() and bool(row["has_voted"]),
        )

    def add_question(self, session_id: int, text: str) -> Question:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO questions (session_id, text) VALUES (?, ?)", (session_id, text)
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._question_from_row(row)

    def get_question(self, session_id: int, question_id: int) -> Question | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ? AND session_id = ?", (question_id, session_id)
            ).fetchone()
            return self._question_from_row(row) if row else None

    def get_questions(self, session_id: int, participant_id: str | None = None) -> list[Question]:
        """Questions sorted by votes. With a participant_id, marks the ones they voted for."""
        with self._connect() as connection:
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

    def vote_question(self, question_id: int, participant_id: str) -> tuple[Question, bool]:
        """Record one participant's vote. Returns (question, counted);
        counted is False when this participant had already voted for it."""
        with self._connect() as connection:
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

    def mark_question_answered(self, question_id: int, answered: bool) -> Question:
        with self._connect() as connection:
            connection.execute(
                "UPDATE questions SET answered = ? WHERE id = ?", (int(answered), question_id)
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ?", (question_id,)
            ).fetchone()
            return self._question_from_row(row)

    def set_category(self, question_id: int, category: str, flagged: bool = False) -> bool:
        """Save the AI category and flag, unless the question already has a category.
        Returns True if saved."""
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE questions SET category = ?, flagged = ? WHERE id = ? AND category IS NULL",
                (category, int(flagged), question_id),
            )
            return cursor.rowcount == 1

    def set_category_by_presenter(self, question_id: int, category: str) -> Question:
        """The presenter's choice replaces the AI's, and the AI never changes it again."""
        with self._connect() as connection:
            connection.execute(
                "UPDATE questions SET category = ?, category_by_presenter = 1 WHERE id = ?",
                (category, question_id),
            )
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ?", (question_id,)
            ).fetchone()
            return self._question_from_row(row)

    def uncategorized_questions(self) -> list[Question]:
        """Questions still waiting for a category, oldest first."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM questions WHERE category IS NULL ORDER BY id"
            ).fetchall()
            return [self._question_from_row(row) for row in rows]

    def delete_question(self, session_id: int, question_id: int) -> bool:
        """Delete a question and its votes. Returns False if it didn't exist."""
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM questions WHERE id = ? AND session_id = ?", (question_id, session_id)
            )
            return cursor.rowcount > 0

    def delete_for_session(self, session_id: int) -> int:
        """Delete all questions (and votes) of an event. Returns how many questions."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM questions WHERE session_id = ?", (session_id,))
            return cursor.rowcount

    def session_ids(self) -> list[int]:
        """The events that have questions here."""
        with self._connect() as connection:
            return [row[0] for row in connection.execute("SELECT DISTINCT session_id FROM questions")]

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM questions")
            connection.execute("DELETE FROM sqlite_sequence WHERE name = 'questions'")


store = QuestionStore()
