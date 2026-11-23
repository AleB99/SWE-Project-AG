"""HTTP API of the categorizer service. It has no database: text in, category out."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import categorizer

app = FastAPI(title="LiveQA Categorizer")


class CategorizeRequest(BaseModel):
    text: str = Field(min_length=1)


class CategorizeResponse(BaseModel):
    category: str


# A plain def, so FastAPI runs the slow model call in a worker thread
@app.post("/categorize", response_model=CategorizeResponse)
def categorize(request: CategorizeRequest) -> CategorizeResponse:
    category = categorizer.categorize(request.text)
    if category is None:
        raise HTTPException(status_code=503, detail="The AI model is unavailable")
    return CategorizeResponse(category=category)
