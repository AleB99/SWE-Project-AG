"""HTTP API of the categorizer service. It has no database: text in, category and flag out."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import categorizer

app = FastAPI(title="LiveQA Categorizer")


class CategorizeRequest(BaseModel):
    text: str = Field(min_length=1)


class CategorizeResponse(BaseModel):
    category: str
    # True when the AI thinks the presenter should review the question (US10)
    inappropriate: bool


@app.get("/health")
def health() -> dict:
    """For deployment health checks. Up even while the model is unreachable,
    because /categorize then answers 503 on its own."""
    return {"status": "ok"}


# A plain def, so FastAPI runs the slow model call in a worker thread
@app.post("/categorize", response_model=CategorizeResponse)
def categorize(request: CategorizeRequest) -> CategorizeResponse:
    result = categorizer.categorize(request.text)
    if result is None:
        raise HTTPException(status_code=503, detail="The AI model is unavailable")
    return CategorizeResponse(**result)
