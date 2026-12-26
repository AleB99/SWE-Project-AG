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
                CREATE TABLE IF NOT EXISTS deleted_sessions (id INTEGER PRIMARY KEY);
                CREATE INDEX IF NOT EXISTS questions_by_session ON questions (session_id);
                CREATE TABLE IF NOT EXISTS submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    receipt TEXT NOT NULL UNIQUE,
                    text TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    reason TEXT,
                    question_id INTEGER,
                    published INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS submissions_outbox ON submissions (id)
                    WHERE status = 'pending' AND published = 0;
                CREATE TABLE IF NOT EXISTS votes (
                    question_id INTEGER NOT NULL,
                    participant_id TEXT NOT NULL,
                    PRIMARY KEY (question_id, participant_id),
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                );
                """
            )
            # Serialize migrations when multiple workers open an older database.
            connection.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in connection.execute("PRAGMA table_info(questions)")}
            if "hidden" not in columns:
                connection.execute("ALTER TABLE questions ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0")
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
            hidden=bool(row["hidden"]), flagged=bool(row["flagged"]),
            category_by_presenter=bool(row["category_by_presenter"]),
            has_voted="has_voted" in row.keys() and bool(row["has_voted"]),
        )

    @staticmethod
    def _insert_question(connection: sqlite3.Connection, session_id: int, text: str) -> int | None:
        cursor = connection.execute(
            """INSERT INTO questions (session_id, text)
               SELECT ?, ? WHERE NOT EXISTS (SELECT 1 FROM deleted_sessions WHERE id = ?)""",
            (session_id, text, session_id),
        )
        return cursor.lastrowid if cursor.rowcount else None

    def add_question(self, session_id: int, text: str) -> Question | None:
        with self._connect() as connection:
            question_id = self._insert_question(connection, session_id, text)
            if question_id is None:
                return None
            row = connection.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
            return self._question_from_row(row)

    def save_submission(self, session_id: int, receipt: str, text: str) -> int:
        with self._connect() as connection:
            return connection.execute(
                "INSERT INTO submissions (session_id, receipt, text) VALUES (?, ?, ?)",
                (session_id, receipt, text),
            ).lastrowid

    def submission_status(self, session_id: int, receipt: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT status, reason, question_id FROM submissions
                   WHERE session_id = ? AND receipt = ?""",
                (session_id, receipt),
            ).fetchone()
            return dict(row) if row else None

    def unpublished_submissions(self) -> list[int]:
        with self._connect() as connection:
            return [row[0] for row in connection.execute(
                "SELECT id FROM submissions WHERE status = 'pending' AND published = 0 ORDER BY id LIMIT 100"
            )]

    def mark_submission_published(self, submission_id: int) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE submissions SET published = 1 WHERE id = ?", (submission_id,))

    def pending_session(self, submission_id: int) -> int | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT session_id FROM submissions WHERE id = ? AND status = 'pending'", (submission_id,)
            ).fetchone()
            return row[0] if row else None

    def resolve_submission(self, submission_id: int, reason: str | None) -> int | None:
        with self._connect() as connection:
            # The receipt and the question change together, even on duplicate delivery.
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT session_id, text FROM submissions WHERE id = ? AND status = 'pending'",
                (submission_id,),
            ).fetchone()
            if row is None:
                return None
            question_id = None
            if reason is None:
                question_id = self._insert_question(connection, row["session_id"], row["text"])
                if question_id is None:
                    reason = "event_missing"
            connection.execute(
                """UPDATE submissions SET status = ?, reason = ?, question_id = ?, text = NULL
                   WHERE id = ?""",
                ("accepted" if question_id is not None else "rejected", reason, question_id, submission_id),
            )
            return question_id

    def get_question(self, session_id: int, question_id: int) -> Question | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM questions WHERE id = ? AND session_id = ?", (question_id, session_id)
            ).fetchone()
            return self._question_from_row(row) if row else None

    def get_questions(
        self, session_id: int, participant_id: str | None = None, include_hidden: bool = False
    ) -> list[Question]:
        """Questions sorted by votes. With a participant_id, marks the ones they voted for."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT q.*, EXISTS(
                    SELECT 1 FROM votes v
                    WHERE v.question_id = q.id AND v.participant_id = ?
                ) AS has_voted
                FROM questions q
                WHERE q.session_id = ? AND (? OR q.hidden = 0)
                ORDER BY q.votes DESC, q.id ASC
                """,
                (participant_id or "", session_id, include_hidden),
            ).fetchall()
            return [self._question_from_row(row) for row in rows]

    def change_vote(
        self, session_id: int, question_id: int, participant_id: str, removing: bool
    ) -> tuple[Question | None, bool]:
        with self._connect() as connection:
            # Serialize visibility checks with hide/delete and vote mutations.
            connection.execute("BEGIN IMMEDIATE")
            visible = connection.execute(
                "SELECT 1 FROM questions WHERE id = ? AND session_id = ? AND hidden = 0",
                (question_id, session_id),
            ).fetchone()
            if not visible:
                return None, False
            if removing:
                sql = "DELETE FROM votes WHERE question_id = ? AND participant_id = ?"
            else:
                sql = "INSERT OR IGNORE INTO votes (question_id, participant_id) VALUES (?, ?)"
            changed = connection.execute(sql, (question_id, participant_id)).rowcount == 1
            if changed:
                connection.execute("UPDATE questions SET votes = votes + ? WHERE id = ?",
                                   (-1 if removing else 1, question_id))
            row = connection.execute("SELECT *, ? AS has_voted FROM questions WHERE id = ?",
                                     (not removing, question_id)).fetchone()
            return self._question_from_row(row), changed

    def set_hidden(self, session_id: int, question_id: int, hidden: bool) -> Question | None:
        with self._connect() as connection:
            row = connection.execute(
                "UPDATE questions SET hidden = ? WHERE id = ? AND session_id = ? RETURNING *",
                (hidden, question_id, session_id),
            ).fetchone()
            return self._question_from_row(row) if row else None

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
            connection.execute("INSERT OR IGNORE INTO deleted_sessions VALUES (?)", (session_id,))
            cursor = connection.execute("DELETE FROM questions WHERE session_id = ?", (session_id,))
            return cursor.rowcount

    def session_ids(self) -> list[int]:
        """The events that have questions here."""
        with self._connect() as connection:
            return [row[0] for row in connection.execute("SELECT DISTINCT session_id FROM questions")]

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM submissions")
            connection.execute("DELETE FROM deleted_sessions")
            connection.execute("DELETE FROM questions")
            connection.execute("DELETE FROM sqlite_sequence WHERE name = 'questions'")


store = QuestionStore()
