"""Question service: asking, listing, voting, answering and removing questions.
Owns the `questions` and `votes` tables; asks the categorizer for AI categories
and the event service whether an event exists and is open."""
from __future__ import annotations

import asyncio
import threading
from contextlib import asynccontextmanager, suppress

from app import categorizer, events
from app.database import store
from app.models import Category, Question
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query

CATCH_UP_INTERVAL_SECONDS = 60
ORPHAN_CLEANUP_INTERVAL_SECONDS = 60 * 60
# Set at shutdown so a running background job stops instead of holding the server open
stopping = threading.Event()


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


def delete_orphans() -> int:
    """Delete questions of events that no longer exist, in case the event service's
    "event deleted" call never arrived. Returns how many questions were deleted."""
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


async def repeat(job, interval_seconds: int) -> None:
    # Runs in a thread so the server never waits for the AI or the event service
    while True:
        await asyncio.to_thread(job)
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    stopping.clear()
    tasks = [
        asyncio.create_task(repeat(categorize_missing, CATCH_UP_INTERVAL_SECONDS)),
        asyncio.create_task(repeat(delete_orphans, ORPHAN_CLEANUP_INTERVAL_SECONDS)),
    ]
    yield
    stopping.set()
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="LiveQA Question Service", lifespan=lifespan)


def get_event_or_404(session_id: int) -> dict:
    try:
        event = events.get_event(session_id)
    except events.EventServiceUnavailable:
        raise HTTPException(status_code=503, detail="The event service is unavailable") from None
    if event is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return event


PresenterKey = Header(None, alias="X-Presenter-Key", description="Secret returned when the event was created")


def require_presenter(session_id: int, presenter_key: str | None) -> None:
    """Only the event's presenter may manage its questions (US16). The event service checks the key."""
    try:
        allowed = events.is_presenter(session_id, presenter_key)
    except events.EventServiceUnavailable:
        raise HTTPException(status_code=503, detail="The event service is unavailable") from None
    if allowed is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if not allowed:
        raise HTTPException(status_code=403, detail="Only the presenter can do this")


def ensure_open(event: dict) -> None:
    if event.get("closed_at") is not None:
        raise HTTPException(status_code=409, detail="Event is closed")


def get_question_or_404(session_id: int, question_id: int) -> Question:
    question = store.get_question(session_id, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@app.get("/health")
def health():
    """For deployment health checks: the API is up and the database answers."""
    store.session_ids()
    return {"status": "ok"}


@app.post("/sessions/{session_id}/questions", response_model=Question)
def create_question(
    session_id: int,
    background_tasks: BackgroundTasks,
    text: str = Query(..., description="Question text"),
):
    clean_text = text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Question text cannot be empty")
    ensure_open(get_event_or_404(session_id))
    question = store.add_question(session_id, clean_text)
    # Runs after the response is sent, so submitting never waits for the AI
    background_tasks.add_task(categorize_question, question.id, question.text)
    return question


@app.get("/sessions/{session_id}/questions", response_model=list[Question])
def get_questions(
    session_id: int,
    participant_id: str | None = Query(
        None, max_length=64, description="Marks the questions this participant voted for"
    ),
):
    get_event_or_404(session_id)
    return store.get_questions(session_id, participant_id)


@app.post("/sessions/{session_id}/questions/{question_id}/vote", response_model=Question)
def vote_question(
    session_id: int,
    question_id: int,
    participant_id: str = Query(
        ..., min_length=1, max_length=64, description="Anonymous ID of the voting participant"
    ),
):
    ensure_open(get_event_or_404(session_id))
    get_question_or_404(session_id, question_id)
    question, counted = store.vote_question(question_id, participant_id)
    if not counted:
        raise HTTPException(status_code=409, detail="You already voted for this question")
    return question


@app.patch("/sessions/{session_id}/questions/{question_id}/answered", response_model=Question)
def mark_question_answered(
    session_id: int,
    question_id: int,
    answered: bool = Query(..., description="Whether the question is answered"),
    presenter_key: str | None = PresenterKey,
):
    require_presenter(session_id, presenter_key)
    get_question_or_404(session_id, question_id)
    return store.mark_question_answered(question_id, answered)


@app.patch("/sessions/{session_id}/questions/{question_id}/category", response_model=Question)
def set_category(
    session_id: int,
    question_id: int,
    category: Category = Query(..., description="The category the presenter chose"),
    presenter_key: str | None = PresenterKey,
):
    """The presenter overrides the AI's category (US14); the AI never changes it after that."""
    require_presenter(session_id, presenter_key)
    get_question_or_404(session_id, question_id)
    return store.set_category_by_presenter(question_id, category)


@app.delete("/sessions/{session_id}/questions/{question_id}", status_code=204)
def delete_question(session_id: int, question_id: int, presenter_key: str | None = PresenterKey):
    """Remove a question, e.g. one the AI flagged as inappropriate (US10)."""
    require_presenter(session_id, presenter_key)
    if not store.delete_question(session_id, question_id):
        raise HTTPException(status_code=404, detail="Question not found")


@app.delete("/sessions/{session_id}/questions", status_code=204)
def delete_event_questions(session_id: int):
    """Called by the event service when an event is deleted. Not reachable through the gateway."""
    store.delete_for_session(session_id)
