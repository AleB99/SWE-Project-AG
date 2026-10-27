from __future__ import annotations

from secrets import token_hex
from app.models import Question, Session


class InMemoryStore:
    """In-memory data store for live sessions and questions."""

    def __init__(self) -> None:
        self.sessions: dict[int, Session] = {}
        self.sessions_by_code: dict[str, Session] = {}
        self._next_session_id = 1
        self._next_question_id = 1

    def create_session(self, title: str) -> Session:
        join_code = token_hex(3).upper()
        while join_code in self.sessions_by_code:
            join_code = token_hex(3).upper()

        session = Session(
            id=self._next_session_id,
            title=title,
            join_code=join_code,
        )
        self.sessions[self._next_session_id] = session
        self.sessions_by_code[join_code] = session
        self._next_session_id += 1
        return session

    def list_sessions(self) -> list[Session]:
        return list(self.sessions.values())

    def get_session(self, session_id: int) -> Session | None:
        return self.sessions.get(session_id)

    def get_session_by_code(self, join_code: str) -> Session | None:
        return self.sessions_by_code.get(join_code.strip().upper())

    def add_question(self, session_id: int, text: str) -> Question | None:
        session = self.get_session(session_id)
        if session is None:
            return None
        question = Question(
            id=self._next_question_id,
            session_id=session_id,
            text=text,
        )
        session.questions[self._next_question_id] = question
        self._next_question_id += 1
        return question

    def get_questions(self, session_id: int) -> list[Question] | None:
        session = self.get_session(session_id)
        if session is None:
            return None
        return sorted(session.questions.values(), key=lambda q: q.votes, reverse=True)

    def vote_question(self, session_id: int, question_id: int) -> Question | None:
        session = self.get_session(session_id)
        if session is None:
            return None
        question = session.questions.get(question_id)
        if question is None:
            return None
        question.votes += 1
        return question

    def mark_question_answered(
        self, session_id: int, question_id: int, answered: bool
    ) -> Question | None:
        session = self.get_session(session_id)
        if session is None:
            return None
        question = session.questions.get(question_id)
        if question is None:
            return None
        question.answered = answered
        return question

    def clear(self) -> None:
        """Reset state (useful for tests)."""
        self.sessions.clear()
        self.sessions_by_code.clear()
        self._next_session_id = 1
        self._next_question_id = 1


# Singleton instance
store = InMemoryStore()
