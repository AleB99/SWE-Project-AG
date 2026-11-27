"""User service: anonymous users and who is online in which event (US18).
Owns the `users` and `participants` tables; asks the event service whether an event exists."""
from __future__ import annotations

import asyncio
import threading
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Path

from app import events
from app.database import store
from app.models import ONLINE_WINDOW, ParticipantCount, User

ORPHAN_CLEANUP_INTERVAL_SECONDS = 60 * 60
# Set at shutdown so a running cleanup stops instead of holding the server open
stopping = threading.Event()

UserId = Path(..., min_length=1, max_length=64, description="Anonymous ID made by the browser")


def delete_orphans() -> int:
    """Remove participants of events that no longer exist, in case the event service's
    "event deleted" call never arrived. Returns how many were removed."""
    deleted = 0
    for session_id in store.session_ids():
        if stopping.is_set():
            break
        try:
            if events.get_event(session_id) is None:
                deleted += store.delete_for_session(session_id)
        except events.EventServiceUnavailable:
            break  # can't tell now: try again next round
    return deleted


async def cleanup_loop() -> None:
    while True:
        await asyncio.to_thread(delete_orphans)
        await asyncio.sleep(ORPHAN_CLEANUP_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    stopping.clear()
    task = asyncio.create_task(cleanup_loop())
    yield
    stopping.set()
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="LiveQA User Service", lifespan=lifespan)


def ensure_event_exists(session_id: int) -> None:
    try:
        event = events.get_event(session_id)
    except events.EventServiceUnavailable:
        raise HTTPException(status_code=503, detail="The event service is unavailable")
    if event is None:
        raise HTTPException(status_code=404, detail="Session not found")


@app.get("/health")
def health():
    """For deployment health checks: the API is up and the database answers."""
    store.session_ids()
    return {"status": "ok"}


@app.put("/sessions/{session_id}/participants/{user_id}", status_code=204)
def heartbeat(session_id: int, user_id: str = UserId):
    """Sent by a participant's page every 2 seconds: this user is online in this event.
    The event is only checked the first time, so the event service isn't asked every 2 seconds."""
    if not store.is_participant(session_id, user_id):
        ensure_event_exists(session_id)
    store.touch(session_id, user_id)


@app.post("/sessions/{session_id}/participants/{user_id}/leave", status_code=204)
def leave(session_id: int, user_id: str = UserId):
    """Sent by a participant's page when it closes, so the count drops at once."""
    store.leave(session_id, user_id)


@app.get("/sessions/{session_id}/participants", response_model=ParticipantCount)
def count_participants(session_id: int):
    """How many participants have the event open right now (US18)."""
    ensure_event_exists(session_id)
    return store.count_online(session_id, datetime.now(timezone.utc) - ONLINE_WINDOW)


@app.get("/users/{user_id}", response_model=User)
def get_user(user_id: str = UserId):
    user = store.get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.delete("/sessions/{session_id}/participants", status_code=204)
def delete_event_participants(session_id: int):
    """Called by the event service when an event is deleted. Not reachable through the gateway."""
    store.delete_for_session(session_id)
