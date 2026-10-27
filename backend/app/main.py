from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.database import store
from app.models import Question, Session

app = FastAPI(
    title="Live Q&A API",
    description="Backend API for live Q&A sessions and interactive voting.",
    version="1.0.0",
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


def get_question_or_404(session: Session, question_id: int) -> Question:
    question = session.questions.get(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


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


# Question Endpoints
@app.post("/sessions/{session_id}/questions", response_model=Question)
def create_question(session_id: int, text: str = Query(..., description="Question text")):
    clean_text = text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Question text cannot be empty")

    get_session_or_404(session_id)
    question = store.add_question(session_id, clean_text)
    return question


@app.get("/sessions/{session_id}/questions", response_model=list[Question])
def get_questions(session_id: int):
    get_session_or_404(session_id)
    return store.get_questions(session_id)


# Vote & Answer Endpoints
@app.post("/sessions/{session_id}/questions/{question_id}/vote", response_model=Question)
def vote_question(session_id: int, question_id: int):
    session = get_session_or_404(session_id)
    get_question_or_404(session, question_id)
    return store.vote_question(session_id, question_id)


@app.patch("/sessions/{session_id}/questions/{question_id}/answered", response_model=Question)
def mark_question_answered(
    session_id: int,
    question_id: int,
    answered: bool = Query(..., description="Whether the question is answered"),
):
    session = get_session_or_404(session_id)
    get_question_or_404(session, question_id)
    return store.mark_question_answered(session_id, question_id, answered)
