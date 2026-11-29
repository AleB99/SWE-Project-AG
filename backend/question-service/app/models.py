from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

# The AI categories; the same names as backend/categorizer/app/categorizer.py
Category = Literal["Theory", "Exercises", "Exam", "Organization", "Feedback", "Other"]


class Question(BaseModel):
    id: int
    session_id: int
    text: str
    votes: int = 0
    answered: bool = False
    # Set by the AI a few seconds after the question is submitted; None until then
    category: str | None = None
    # True once the presenter chose the category; the AI never changes it after that (US14)
    category_by_presenter: bool = False
    # Set by the AI together with the category when the question looks inappropriate
    flagged: bool = False
    # True when the participant asking for the list has voted for this question
    has_voted: bool = False
