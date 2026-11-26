from __future__ import annotations

from datetime import datetime, timedelta

from pydantic import BaseModel, Field, computed_field

# Closed events are deleted automatically this long after closing.
CLOSED_EVENT_RETENTION = timedelta(days=7)
# A participant counts as online if their page refreshed within this time (US18).
# Participant pages refresh every 2 seconds, so this survives a few missed refreshes.
# Leaving the page normally reports it right away; this only catches pages that
# vanish silently (a phone locking, a lost connection).
ONLINE_WINDOW = timedelta(seconds=10)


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


class Session(BaseModel):
    id: int
    title: str
    join_code: str
    closed_at: datetime | None = None
    questions: dict[int, Question] = Field(default_factory=dict)

    @computed_field
    @property
    def deletes_at(self) -> datetime | None:
        """When a closed event will be deleted automatically."""
        return self.closed_at + CLOSED_EVENT_RETENTION if self.closed_at else None


class ParticipantCount(BaseModel):
    """How big the audience of an event is (US18)."""
    # Participants whose page is open right now
    online: int
