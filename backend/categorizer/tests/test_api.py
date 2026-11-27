"""Tests for the HTTP contract of the categorizer service."""
import pytest
from fastapi.testclient import TestClient

from app import categorizer
from app.main import app

client = TestClient(app)


def test_categorize_returns_category(monkeypatch):
    result = {"category": "Exam", "inappropriate": False}
    monkeypatch.setattr(categorizer, "categorize", lambda text: result)
    response = client.post("/categorize", json={"text": "When is the exam?"})
    assert response.status_code == 200
    assert response.json() == {"category": "Exam", "inappropriate": False}


def test_categorize_returns_inappropriate_flag(monkeypatch):
    result = {"category": "Feedback", "inappropriate": True}
    monkeypatch.setattr(categorizer, "categorize", lambda text: result)
    response = client.post("/categorize", json={"text": "You are an idiot"})
    assert response.json()["inappropriate"] is True


def test_categorize_returns_503_when_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(categorizer, "categorize", lambda text: None)
    response = client.post("/categorize", json={"text": "When is the exam?"})
    assert response.status_code == 503


@pytest.mark.parametrize("body", [{}, {"text": ""}, {"text": 5}])
def test_categorize_rejects_invalid_requests(body):
    assert client.post("/categorize", json=body).status_code == 422


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
