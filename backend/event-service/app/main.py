"""Event service: creates, finds, closes and deletes events. Owns the `sessions` table."""

from __future__ import annotations

import asyncio
import re
import secrets
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime

from app import accounts, notify
from app.database import store
from app.models import CLOSED_EVENT_RETENTION, Session
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response

CLEANUP_INTERVAL_SECONDS = 60 * 60
PARTICIPANT_COOKIE = "liveqa_participant"
PRESENTER_COOKIE_PREFIX = "liveqa_presenter_"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def delete_expired_events() -> int:
    """Delete events that were closed longer ago than the retention period, with their data."""
    deleted = store.delete_closed_before(datetime.now(UTC) - CLOSED_EVENT_RETENTION)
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
accounts.initialize()


def presenter_cookie_name(session_id: int) -> str:
    return f"{PRESENTER_COOKIE_PREFIX}{session_id}"


def read_presenter_token(request: Request, session_id: int) -> str | None:
    value = request.cookies.get(presenter_cookie_name(session_id), "")
    return value if re.fullmatch(r"[0-9a-f]{64}", value) else None


def is_secure_request(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"


def account_id_for_request(request: Request) -> int | None:
    account = accounts.account_for_token(request.cookies.get("liveqa_account"))
    return account["id"] if account else None


def with_can_manage(session: Session, request: Request) -> Session:
    can_manage = bool(
        store.is_presenter(
            session.id, read_presenter_token(request, session.id), account_id_for_request(request)
        )
    )
    return session.model_copy(update={"can_manage": can_manage})


def get_session_or_404(session_id: int) -> Session:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def require_presenter(session_id: int, presenter_token: str | None, account_id: int | None = None) -> None:
    """Only the event's presenter may manage it (US16): 404 if it doesn't exist, 403 for others."""
    allowed = store.is_presenter(session_id, presenter_token, account_id)
    if allowed is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if not allowed:
        raise HTTPException(status_code=403, detail="Only the presenter can do this")


@app.get("/health")
def health():
    """For deployment health checks: the API is up and the database answers."""
    store.list_sessions()
    return {"status": "ok"}


@app.post("/sessions", response_model=Session)
def create_session(
    request: Request, response: Response, title: str = Query(..., description="Title of the session")
):
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")
    session, presenter_token = store.create_session(clean_title, account_id_for_request(request))
    if not session.account_owned:
        response.set_cookie(
            key=presenter_cookie_name(session.id),
            value=presenter_token,
            max_age=COOKIE_MAX_AGE,
            path="/",
            httponly=True,
            samesite="lax",
            secure=is_secure_request(request),
        )
    response.headers["Cache-Control"] = "no-store"
    return session.model_copy(update={"can_manage": True})


@app.get("/sessions", response_model=list[Session])
def get_sessions(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return [with_can_manage(s, request) for s in store.list_sessions()]


@app.get("/account/events", response_model=list[Session])
def account_events(request: Request, response: Response):
    account_id = account_id_for_request(request)
    if account_id is None:
        raise HTTPException(401, "Not signed in")
    response.headers["Cache-Control"] = "no-store"
    return [
        session.model_copy(update={"can_manage": True}) for session in store.list_owned_sessions(account_id)
    ]


@app.get("/sessions/{session_id}", response_model=Session)
def get_session(session_id: int, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    session = with_can_manage(get_session_or_404(session_id), request)
    if session.can_manage:
        return session.model_copy(update={"participant_count": store.participant_count(session_id)})
    return session


@app.get("/join/{join_code}", response_model=Session)
def join_session(join_code: str, request: Request, response: Response):
    session = store.get_session_by_code(join_code)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    response.headers["Cache-Control"] = "no-store"
    return with_can_manage(session, request)


@app.post("/join/{join_code}", response_model=Session)
def record_join(join_code: str, request: Request, response: Response):
    session = join_session(join_code, request, response)
    if session.closed_at is not None:
        return session

    # Use the same browser identity as the question service uses for votes.
    participant_id = request.cookies.get(PARTICIPANT_COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{64}", participant_id):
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
    store.record_join(session.id, participant_id)
    return session


@app.patch("/sessions/{session_id}/title", response_model=Session)
def rename_session(session_id: int, request: Request, response: Response, title: str):
    require_presenter(session_id, read_presenter_token(request, session_id), account_id_for_request(request))
    if not 1 <= len(title.strip()) <= 150:
        raise HTTPException(status_code=400, detail="Use a title of 1–150 characters")
    session = store.rename(session_id, title.strip())
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    response.headers["Cache-Control"] = "no-store"
    return session.model_copy(update={"can_manage": True})


@app.patch("/sessions/{session_id}/vote-removal", response_model=Session)
def set_vote_removal(session_id: int, request: Request, response: Response, allowed: bool):
    require_presenter(session_id, read_presenter_token(request, session_id), account_id_for_request(request))
    session = store.set_vote_removal(session_id, allowed)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    response.headers["Cache-Control"] = "no-store"
    return session.model_copy(update={"can_manage": True})


@app.patch("/sessions/{session_id}/closed", response_model=Session)
def set_session_closed(
    session_id: int,
    request: Request,
    response: Response,
    closed: bool = Query(..., description="True to close the event, false to reopen it"),
):
    require_presenter(session_id, read_presenter_token(request, session_id), account_id_for_request(request))
    response.headers["Cache-Control"] = "no-store"
    return store.set_closed(session_id, closed).model_copy(update={"can_manage": True})


@app.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, request: Request, response: Response, background_tasks: BackgroundTasks):
    require_presenter(session_id, read_presenter_token(request, session_id), account_id_for_request(request))
    if not store.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    response.delete_cookie(
        key=presenter_cookie_name(session_id),
        path="/",
        httponly=True,
        samesite="lax",
        secure=is_secure_request(request),
    )
    response.headers["Cache-Control"] = "no-store"
    # After the response: the question service deletes the event's questions
    background_tasks.add_task(notify.event_deleted, session_id)


@app.get("/sessions/{session_id}/presenter-check", status_code=204)
def check_presenter(session_id: int, request: Request):
    """For the question service: is this the event's presenter? 204 yes, 403 no.
    Internal only: the gateway does not let browsers call it."""
    require_presenter(session_id, read_presenter_token(request, session_id), account_id_for_request(request))


ACCOUNT_COOKIE = "liveqa_account"


def set_account_cookie(response: Response, request: Request, account_id: int):
    response.set_cookie(
        ACCOUNT_COOKIE,
        accounts.create_session(account_id),
        max_age=86400 * 30,
        httponly=True,
        samesite="lax",
        secure=is_secure_request(request),
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"


@app.post("/account/register", status_code=201)
def register_account(credentials: accounts.Credentials, request: Request, response: Response):
    account_id = accounts.register(credentials.email, credentials.password)
    if account_id is None:
        raise HTTPException(409, "Email already registered")
    set_account_cookie(response, request, account_id)
    return {"email": credentials.email}


@app.post("/account/login")
def login_account(credentials: accounts.Credentials, request: Request, response: Response):
    if not accounts.reserve_login_attempt(credentials.email):
        raise HTTPException(429, "Too many attempts. Try again later.", headers={"Retry-After": "900"})
    account_id = accounts.authenticate(credentials.email, credentials.password)
    if account_id is None:
        raise HTTPException(401, "Invalid email or password")
    accounts.clear_login_attempts(credentials.email)
    set_account_cookie(response, request, account_id)
    return {"email": credentials.email}


@app.get("/account")
def current_account(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    account = accounts.account_for_token(request.cookies.get(ACCOUNT_COOKIE))
    if account is None:
        raise HTTPException(401, "Not signed in")
    return {"email": account["email"]}


@app.post("/account/logout", status_code=204)
def logout_account(request: Request, response: Response):
    accounts.logout(request.cookies.get(ACCOUNT_COOKIE))
    response.delete_cookie(
        ACCOUNT_COOKIE, path="/", httponly=True, samesite="lax", secure=is_secure_request(request)
    )
    response.headers["Cache-Control"] = "no-store"
