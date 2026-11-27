from __future__ import annotations

from pydantic import BaseModel


class Question(BaseModel):
    id: int
    session_id: int
    text: str
    votes: int = 0
    answered: bool = False
    # Set by the AI a few seconds after the question is submitted; None until then
    category: str | None = None
    # Set by the AI together with the category when the question looks inappropriate
    flagged: bool = False
    # True when the participant asking for the list has voted for this question
    has_voted: bool = False
