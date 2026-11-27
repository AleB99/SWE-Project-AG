from __future__ import annotations

import asyncio
import threading
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import BackgroundTasks, FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware

from app import categorizer
from app.database import store
from app.models import (
    CLOSED_EVENT_RETENTION,
    ONLINE_WINDOW,
    ParticipantCount,
    Question,
    Session,
)

CLEANUP_INTERVAL_SECONDS = 60 * 60
CATCH_UP_INTERVAL_SECONDS = 60
# Set at shutdown so a running catch-up stops instead of holding the server open
stopping = threading.Event()


def delete_expired_events() -> int:
    """Delete events that were closed longer ago than the retention period."""
    cutoff = datetime.now(timezone.utc) - CLOSED_EVENT_RETENTION
    return store.delete_closed_before(cutoff)


def categorize_question(question_id: int, text: str) -> None:
    """Ask the AI for a category and flag and save them. Leaves them empty if the AI is unavailable."""
    result = categorizer.categorize(text)
    if result:
        store.set_category(question_id, result["category"], result["inappropriate"])


def categorize_missing() -> int:
    """Categorize questions that have no category yet. Returns how many got one."""
    done = 0
    for question in store.uncategorized_questions():
        if stopping.is_set():
            break
        result = categorizer.categorize(question.text)
        if result is None:
            break  # AI still unavailable: try again next round
        done += store.set_category(question.id, result["category"], result["inappropriate"])
    return done


async def cleanup_loop() -> None:
    while True:
        delete_expired_events()
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)


async def catch_up_loop() -> None:
    # Questions saved while the AI was unavailable (e.g. the model was still
    # downloading) get their category once it's back. Runs in a thread so the
    # server never waits for the AI.
    while True:
        await asyncio.to_thread(categorize_missing)
        await asyncio.sleep(CATCH_UP_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    stopping.clear()
    # Clean up at startup, then once an hour while the server runs
    tasks = [asyncio.create_task(cleanup_loop()), asyncio.create_task(catch_up_loop())]
    yield
    stopping.set()
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="Live Q&A API",
    description="Backend API for live Q&A sessions and interactive voting.",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local dev and network access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Helper functions
def get_session_or_404(session_id: int) -> Session:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def ensure_open(session: Session) -> None:
    if session.closed_at is not None:
        raise HTTPException(status_code=409, detail="Event is closed")


def get_question_or_404(session: Session, question_id: int) -> Question:
    question = session.questions.get(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@app.get("/health")
def health():
    """For deployment health checks: the API is up and the database answers."""
    store.list_sessions()
    return {"status": "ok"}


# Session Endpoints
@app.post("/sessions", response_model=Session)
def create_session(title: str = Query(..., description="Title of the session")):
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    return store.create_session(title=clean_title)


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
def delete_session(session_id: int):
    if not store.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")


# Question Endpoints
@app.post("/sessions/{session_id}/questions", response_model=Question)
def create_question(
    session_id: int,
    background_tasks: BackgroundTasks,
    text: str = Query(..., description="Question text"),
):
    clean_text = text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Question text cannot be empty")

    ensure_open(get_session_or_404(session_id))
    question = store.add_question(session_id, clean_text)
    # Runs after the response is sent, so submitting never waits for the AI
    background_tasks.add_task(categorize_question, question.id, question.text)
    return question


@app.get("/sessions/{session_id}/questions", response_model=list[Question])
def get_questions(
    session_id: int,
    participant_id: str | None = Query(
        None, max_length=64,
        description="Marks the questions this participant voted for and counts them as online",
    ),
):
    get_session_or_404(session_id)
    # Participant pages refresh this list every 2 seconds, which tells us who is online
    if participant_id:
        store.touch_participant(session_id, participant_id)
    return store.get_questions(session_id, participant_id)


@app.get("/sessions/{session_id}/participants", response_model=ParticipantCount)
def count_participants(session_id: int):
    """How many participants have the event open right now (US18)."""
    get_session_or_404(session_id)
    online_since = datetime.now(timezone.utc) - ONLINE_WINDOW
    return store.count_participants(session_id, online_since)


@app.post("/sessions/{session_id}/participants/{participant_id}/leave", status_code=204)
def leave_session(session_id: int, participant_id: str = Path(..., max_length=64)):
    """Sent by a participant's page when it closes, so the count drops at once (US18)."""
    get_session_or_404(session_id)
    store.mark_participant_left(session_id, participant_id)


# Vote & Answer Endpoints
@app.post("/sessions/{session_id}/questions/{question_id}/vote", response_model=Question)
def vote_question(
    session_id: int,
    question_id: int,
    participant_id: str = Query(
        ..., min_length=1, max_length=64, description="Anonymous ID of the voting participant"
    ),
):
    session = get_session_or_404(session_id)
    ensure_open(session)
    get_question_or_404(session, question_id)
    question, counted = store.vote_question(session_id, question_id, participant_id)
    if not counted:
        raise HTTPException(status_code=409, detail="You already voted for this question")
    return question


@app.patch("/sessions/{session_id}/questions/{question_id}/answered", response_model=Question)
def mark_question_answered(
    session_id: int,
    question_id: int,
    answered: bool = Query(..., description="Whether the question is answered"),
):
    session = get_session_or_404(session_id)
    get_question_or_404(session, question_id)
    return store.mark_question_answered(session_id, question_id, answered)


@app.delete("/sessions/{session_id}/questions/{question_id}", status_code=204)
def delete_question(session_id: int, question_id: int):
    """Remove a question, e.g. one the AI flagged as inappropriate (US10)."""
    get_session_or_404(session_id)
    if not store.delete_question(session_id, question_id):
        raise HTTPException(status_code=404, detail="Question not found")
