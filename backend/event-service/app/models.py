from __future__ import annotations

from datetime import datetime, timedelta

from pydantic import BaseModel, computed_field

# Closed events are deleted automatically this long after closing.
CLOSED_EVENT_RETENTION = timedelta(days=7)


class Session(BaseModel):
    """An event (called a session in the API). Its questions live in the question service."""

    id: int
    title: str
    join_code: str
    closed_at: datetime | None = None
    # Whether the event was issued a presenter token.
    protected: bool = False
    can_manage: bool = False
    account_owned: bool = False
    allow_vote_removal: bool = True
    participant_count: int | None = None

    @computed_field
    @property
    def deletes_at(self) -> datetime | None:
        """When a closed event will be deleted automatically."""
        return self.closed_at + CLOSED_EVENT_RETENTION if self.closed_at else None
