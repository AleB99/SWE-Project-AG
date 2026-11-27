from __future__ import annotations

from datetime import datetime, timedelta

from pydantic import BaseModel

# A participant counts as online if their page reported in within this time (US18).
# Participant pages report every 2 seconds, so this survives a few missed reports.
# Leaving the page normally reports it right away; this only catches pages that
# vanish silently (a phone locking, a lost connection).
ONLINE_WINDOW = timedelta(seconds=10)


class User(BaseModel):
    """An anonymous user: one browser. The ID is made up by the browser itself."""

    id: str
    created_at: datetime
    last_seen: datetime


class ParticipantCount(BaseModel):
    """How big the audience of an event is (US18)."""

    # Participants whose page is open right now
    online: int
