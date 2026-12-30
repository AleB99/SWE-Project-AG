"""Question service: asking, listing, voting, answering and removing questions.
Owns the `questions` and `votes` tables; asks the ai_client for AI categories
and the event service whether an event exists and is open."""

from __future__ import annotations

import asyncio
import re
import secrets
import threading
from contextlib import asynccontextmanager, suppress

from app import ai_client, events, messaging, submissions
from app.database import store
from app.models import Category, PublicQuestion, Question
from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse

CATCH_UP_INTERVAL_SECONDS = 60
OUTBOX_INTERVAL_SECONDS = 10
ORPHAN_CLEANUP_INTERVAL_SECONDS = 60 * 60
PARTICIPANT_COOKIE = "liveqa_participant"
PRESENTER_COOKIE_PREFIX = "liveqa_presenter_"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365
# Set at shutdown so a running background job stops instead of holding the server open
stopping = threading.Event()


def categorize_question(question_id: int, text: str) -> None:
    """Ask the AI for a category and flag and save them. Leaves them empty if the AI is unavailable."""
    result = ai_client.categorize(text)
    if result:
        store.set_category(question_id, result["category"], result["inappropriate"])


def categorize_delivery(session_id: int, question_id: int) -> None:
    question = store.get_question(session_id, question_id)
    if question is not None and question.category is None:
        categorize_question(question.id, question.text)


def categorize_missing() -> int:
    """Categorize questions that have no category yet. Returns how many got one."""
    done = 0
    for question in store.uncategorized_questions():
        if stopping.is_set():
            break
        result = ai_client.categorize(question.text)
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
    if messaging.URL:
        tasks.extend([
            asyncio.create_task(repeat(submissions.publish_outbox, OUTBOX_INTERVAL_SECONDS)),
            asyncio.create_task(asyncio.to_thread(
                messaging.consume, messaging.SUBMISSIONS, submissions.verify, 1, stopping,
            )),
            asyncio.create_task(asyncio.to_thread(
                messaging.consume, messaging.CATEGORIZE, categorize_delivery, 2, stopping,
            )),
            asyncio.create_task(asyncio.to_thread(
                messaging.consume, messaging.EVENT_DELETED, store.delete_for_session, 1, stopping,
            )),
        ])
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


def read_hex_cookie(request: Request, name: str) -> str | None:
    value = request.cookies.get(name, "")
    return value if re.fullmatch(r"[0-9a-f]{64}", value) else None


def is_secure_request(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"


def require_presenter(session_id: int, request: Request) -> None:
    """Only the event's presenter may manage its questions (US16). The event service checks the cookie."""
    presenter_token = read_hex_cookie(request, f"{PRESENTER_COOKIE_PREFIX}{session_id}")
    try:
        account_token = read_hex_cookie(request, "liveqa_account")
        if account_token:
            allowed = events.is_presenter(session_id, presenter_token, account_token)
        else:
            allowed = events.is_presenter(session_id, presenter_token)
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


@app.post(
    "/sessions/{session_id}/questions", response_model=PublicQuestion,
    responses={202: {"description": "Saved pending event verification"}},
)
def create_question(
    session_id: int,
    background_tasks: BackgroundTasks,
    text: str | None = Query(None, description="Question text (legacy clients)"),
    body_text: str | None = Body(None, embed=True, alias="text"),
):
    clean_text = (body_text if body_text is not None else text or "").strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Question text cannot be empty")
    if len(clean_text) > 2000:
        raise HTTPException(status_code=400, detail="Maximum question length is 2000")
    try:
        ensure_open(get_event_or_404(session_id))
    except HTTPException as error:
        if error.status_code != 503 or not messaging.URL:
            raise
        receipt = secrets.token_hex(32)
        submission_id = store.save_submission(session_id, receipt, clean_text)
        background_tasks.add_task(submissions.enqueue, submission_id)
        return JSONResponse(
            {"status": "pending", "receipt": receipt}, status_code=202,
            headers={"Cache-Control": "no-store"},
        )
    question = store.add_question(session_id, clean_text)
    if question is None:
        raise HTTPException(status_code=409, detail="Event has been deleted")
    # Runs after the response is sent, so submitting never waits for the AI
    if messaging.URL:
        background_tasks.add_task(messaging.publish_categorization, session_id, question.id)
    else:
        background_tasks.add_task(categorize_question, question.id, question.text)
    return question


@app.get("/sessions/{session_id}/questions/submissions/{receipt}")
def get_submission(session_id: int, receipt: str, response: Response):
    result = store.submission_status(session_id, receipt)
    if result is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    response.headers["Cache-Control"] = "no-store"
    return result


@app.get("/sessions/{session_id}/questions", response_model=list[PublicQuestion | Question])
def get_questions(session_id: int, request: Request, response: Response, presenter: bool = False):
    if presenter:
        require_presenter(session_id, request)
    else:
        get_event_or_404(session_id)
    participant_id = read_hex_cookie(request, PARTICIPANT_COOKIE)
    if participant_id is None:
        participant_id = secrets.token_hex(32)
        response.set_cookie(
            key=PARTICIPANT_COOKIE,
            value=participant_id,
            max_age=COOKIE_MAX_AGE,
            path="/",
            httponly=True,
            samesite="lax",
            secure=is_secure_request(request),
        )
    response.headers["Cache-Control"] = "no-store"
    questions = store.get_questions(session_id, participant_id, include_hidden=presenter)
    if presenter:
        return questions
    return [PublicQuestion.model_validate(q.model_dump()) for q in questions]


@app.delete("/sessions/{session_id}/questions/{question_id}/vote", response_model=PublicQuestion)
@app.post("/sessions/{session_id}/questions/{question_id}/vote", response_model=PublicQuestion)
def vote_question(session_id: int, question_id: int, request: Request):
    event = get_event_or_404(session_id)
    ensure_open(event)
    removing = request.method == "DELETE"
    if removing and not event.get("allow_vote_removal", True):
        raise HTTPException(status_code=403, detail="The presenter disabled vote withdrawal.")
    participant_id = read_hex_cookie(request, PARTICIPANT_COOKIE)
    if participant_id is None:
        raise HTTPException(status_code=400, detail="Please reload the questions and allow cookies to vote.")
    question, counted = store.change_vote(session_id, question_id, participant_id, removing)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    if not counted and not removing:
        raise HTTPException(status_code=409, detail="You already voted for this question")
    return question


@app.patch("/sessions/{session_id}/questions/{question_id}/visibility", response_model=Question)
def set_visibility(session_id: int, question_id: int, hidden: bool, request: Request):
    require_presenter(session_id, request)
    question = store.set_hidden(session_id, question_id, hidden)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@app.post("/sessions/{session_id}/questions/groups")
def group_questions(session_id: int, request: Request):
    require_presenter(session_id, request)
    visible = store.get_questions(session_id)
    if len(visible) < 2:
        return {"groups": []}
    groups = ai_client.group([{"id": q.id, "text": q.text} for q in visible])
    if groups is None:
        raise HTTPException(status_code=503, detail="Question grouping unavailable")
    current = {q.id for q in store.get_questions(session_id)}
    return {"groups": [g for g in groups if current.issuperset(g["question_ids"])]}


@app.post("/sessions/{session_id}/questions/summary")
def summarize_event(session_id: int, request: Request):
    require_presenter(session_id, request)
    visible = store.get_questions(session_id)
    if not visible:
        return {"summary": None, "questions_used": 0, "total_questions": 0}
    # Bound the model input. The store orders questions by votes, then by ID.
    sample = visible[:30]
    summary = ai_client.summarize([{"id": q.id, "text": q.text[:400]} for q in sample])
    if summary is None:
        raise HTTPException(status_code=503, detail="Event summary unavailable")
    current = {q.id for q in store.get_questions(session_id)}
    if any(q.id not in current for q in sample):
        raise HTTPException(status_code=409, detail="Questions changed during generation")
    return {"summary": summary, "questions_used": len(sample), "total_questions": len(visible)}


@app.patch("/sessions/{session_id}/questions/{question_id}/answered", response_model=Question)
def mark_question_answered(
    session_id: int,
    question_id: int,
    request: Request,
    answered: bool = Query(..., description="Whether the question is answered"),
):
    require_presenter(session_id, request)
    get_question_or_404(session_id, question_id)
    return store.mark_question_answered(question_id, answered)


@app.patch("/sessions/{session_id}/questions/{question_id}/category", response_model=Question)
def set_category(
    session_id: int,
    question_id: int,
    request: Request,
    category: Category = Query(..., description="The category the presenter chose"),
):
    """The presenter overrides the AI's category (US14); the AI never changes it after that."""
    require_presenter(session_id, request)
    get_question_or_404(session_id, question_id)
    return store.set_category_by_presenter(question_id, category)


@app.delete("/sessions/{session_id}/questions/{question_id}", status_code=204)
def delete_question(session_id: int, question_id: int, request: Request):
    """Remove a question, e.g. one the AI flagged as inappropriate (US10)."""
    require_presenter(session_id, request)
    if not store.delete_question(session_id, question_id):
        raise HTTPException(status_code=404, detail="Question not found")


@app.delete("/sessions/{session_id}/questions", status_code=204)
def delete_event_questions(session_id: int):
    """Called by the event service when an event is deleted. Not reachable through the gateway."""
    store.delete_for_session(session_id)


suggestion_slots = threading.BoundedSemaphore(2)


@app.post("/sessions/{session_id}/questions/similar")
def suggest_similar(session_id: int, text: str = Body(embed=True, min_length=1, max_length=2000)):
    ensure_open(get_event_or_404(session_id))
    candidates = [q for q in store.get_questions(session_id) if not q.answered][:40]
    if not candidates or not suggestion_slots.acquire(blocking=False):
        return {"question_id": None}
    try:
        match = ai_client.similar(text, [{"id": q.id, "text": q.text} for q in candidates])
    finally:
        suggestion_slots.release()
    if match in {q.id for q in candidates}:
        current = store.get_question(session_id, match)
        if current and not current.hidden and not current.answered:
            return {"question_id": match}
    return {"question_id": None}
