
from fastapi import FastAPI, HTTPException
from app.models import Question

app = FastAPI(title="LiveQ&A API")

questions: dict[int, Question] = {}
id = 1

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/questions")
def get_questions():
    return list(questions.values())

@app.post("/questions")
def create_question(text: str):
    global id

    question = Question(
        id=id,
        text=text,
        votes=0
    )

    questions[id] = question
    id += 1

    return question

@app.post("/questions/{question_id}/vote")
def vote_question(question_id: int):
    question = questions.get(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    question.votes += 1
    return question