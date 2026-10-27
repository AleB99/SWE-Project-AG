from pydantic import BaseModel, Field

class Session(BaseModel):
    id: int
    title: str
    join_code: str
    questions: dict[int, Question] = Field(default_factory=dict) # explicitly creates a fresh dictionary for each model instance

class Question(BaseModel):
    id: int
    session_id: int
    text: str
    votes: int = 0
    answered: bool = False
