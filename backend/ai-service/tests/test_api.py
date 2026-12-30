"""Tests for the HTTP contract of the categorizer service."""
import pytest
from app import categorizer
from app.main import app
from fastapi.testclient import TestClient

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


@pytest.mark.parametrize(("groups", "status"), [
    ([{"title": "Shared", "question_ids": [1, 2]}], 200),
    ([{"title": "Shared", "question_ids": [1, 1]}], 503),
    ([{"title": "Shared", "question_ids": [1, 9]}], 503),
    ([{"title": " ", "question_ids": [1, 2]}], 503),
    ([{"title": "Shared", "question_ids": [1, 2]}] * 2, 503),
    (None, 503),
])
def test_group_contract(monkeypatch, groups, status):
    monkeypatch.setattr(categorizer, "ask_model", lambda *args: {"groups": groups})
    body = {"questions": [{"id": i, "text": "Exam?"} for i in [1, 2]]}
    response = client.post("/groups", json=body)
    assert response.status_code == status
    if status == 200:
        assert response.json() == {"groups": groups}


@pytest.mark.parametrize(("suggestion", "expected"), [(5, 5), (99, None), (None, None)])
def test_match_is_limited_to_candidates(monkeypatch, suggestion, expected):
    monkeypatch.setattr(categorizer, "ask_model", lambda *args: {"question_id": suggestion})
    body = {"draft": "Explain recursion?", "questions": [{"id": 5, "text": "What is recursion?"}]}
    assert client.post("/similar", json=body).json() == {"question_id": expected}


def test_summary_allows_no_course_topics(monkeypatch):
    result = {"overview": "Non ci sono domande sul corso.", "topics": []}

    def ask_model(*args, model):
        assert model == categorizer.OLLAMA_SUMMARY_MODEL
        return result

    monkeypatch.setattr(categorizer, "ask_model", ask_model)
    response = client.post("/summary", json={"questions": [{"id": 1, "text": "Ciao"}]})
    assert response.status_code == 200
    assert response.json() == result
