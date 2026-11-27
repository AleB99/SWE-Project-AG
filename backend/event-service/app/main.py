"""Event service: creates, finds, closes and deletes events. Owns the `sessions` table."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query

from app import notify
from app.database import store
from app.models import CLOSED_EVENT_RETENTION, Session

CLEANUP_INTERVAL_SECONDS = 60 * 60


def delete_expired_events() -> int:
    """Delete events that were closed longer ago than the retention period, with their data."""
    deleted = store.delete_closed_before(datetime.now(timezone.utc) - CLOSED_EVENT_RETENTION)
    for event_id in deleted:
        notify.event_deleted(event_id)
    return len(deleted)


async def cleanup_loop() -> None:
    while True:
        await asyncio.to_thread(delete_expired_events)
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Clean up at startup, then once an hour while the server runs
    task = asyncio.create_task(cleanup_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="LiveQA Event Service", lifespan=lifespan)


def get_session_or_404(session_id: int) -> Session:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.get("/health")
def health():
    """For deployment health checks: the API is up and the database answers."""
    store.list_sessions()
    return {"status": "ok"}


@app.post("/sessions", response_model=Session)
def create_session(title: str = Query(..., description="Title of the session")):
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    return store.create_session(clean_title)


@app.get("/sessions", response_model=list[Session])
def get_sessions():
    return store.list_sessions()


@app.get("/sessions/{session_id}", response_model=Session)
def get_session(session_id: int):
    return get_session_or_404(session_id)


@app.get("/join/{join_code}", response_model=Session)
def join_session(join_code: str):
    session = store.get_session_by_code(join_code)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.patch("/sessions/{session_id}/closed", response_model=Session)
def set_session_closed(
    session_id: int,
    closed: bool = Query(..., description="True to close the event, false to reopen it"),
):
    get_session_or_404(session_id)
    return store.set_closed(session_id, closed)


@app.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, background_tasks: BackgroundTasks):
    if not store.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    # After the response: the question and user services delete the event's data
    background_tasks.add_task(notify.event_deleted, session_id)
