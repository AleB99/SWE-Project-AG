
from secrets import token_hex

from fastapi import FastAPI, HTTPException
from app.models import Session, Question

app = FastAPI(title="LiveQ&A API")

sessions: dict[int, Session] = {}
sessions_by_code: dict[str, Session] = {}

next_session_id = 1
next_question_id = 1

def get_session_or_404(session_id: int) -> Session:
    session = sessions.get(session_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return session

def get_question_or_404(session: Session, question_id: int) -> Question:
    question = session.questions.get(question_id)

    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    return question

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/sessions")
def create_session(title: str):
    global next_session_id

    join_code = token_hex(3).upper()

    while join_code in sessions_by_code:
        join_code = token_hex(3).upper()

    session = Session(
        id=next_session_id,
        title=title,
        join_code=join_code,
    )

    sessions[next_session_id] = session
    sessions_by_code[join_code] = session

    next_session_id += 1

    return session

@app.get("/sessions")
def get_sessions():
    return list(sessions.values())


@app.get("/sessions/{session_id}")
def get_session(session_id: int):
    return get_session_or_404(session_id)


@app.get("/join/{join_code}")
def join_session(join_code: str):
    session = sessions_by_code.get(join_code.upper())

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        )

    return session

@app.post("/sessions/{session_id}/questions")
def create_question(session_id: int, text: str):
    global next_question_id

    session = get_session_or_404(session_id)

    question = Question(
        id=next_question_id,
        session_id=session_id,
        text=text,
    )

    session.questions[next_question_id] = question
    next_question_id += 1

    return question

@app.get("/sessions/{session_id}/questions")
def get_questions(session_id: int):
    session = get_session_or_404(session_id)

    return sorted(session.questions.values(), key = lambda q: q.votes, reverse=True,)

@app.post("/sessions/{session_id}/questions/{question_id}/vote")
def vote_question(session_id: int, question_id: int):
    session = get_session_or_404(session_id)
    question = get_question_or_404(session, question_id)

    question.votes += 1

    return question

@app.patch("/sessions/{session_id}/questions/{question_id}/answered")
def mark_question_answered(session_id: int, question_id: int, answered: bool):
    session = get_session_or_404(session_id)
    question = get_question_or_404(session, question_id)

    question.answered = answered

    return question
