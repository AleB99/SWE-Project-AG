"""Categorizer tests with a fake Ollama server, so they run without the model."""
import io
import json

import pytest

from app import categorizer


def fake_ollama(monkeypatch, content=None, error=None):
    """Make urlopen return `content` as the model's answer (or raise `error`). Returns the sent requests."""
    sent = []

    def fake_urlopen(request, timeout):
        sent.append(json.loads(request.data))
        if error:
            raise error
        return io.BytesIO(json.dumps({"message": {"content": content}}).encode())

    monkeypatch.setattr(categorizer.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_prompt_lists_every_category():
    prompt = categorizer.build_prompt()
    for name, description in categorizer.CATEGORIES.items():
        assert f"- {name}: {description}" in prompt
    assert "Examples" not in prompt


def test_prompt_with_examples():
    prompt = categorizer.build_prompt([("When is the exam?", "Exam")])
    assert '"When is the exam?" -> Exam' in prompt


def test_categorize_returns_model_answer(monkeypatch):
    sent = fake_ollama(monkeypatch, '{"category": "Theory"}')
    assert categorizer.categorize("What is recursion?") == "Theory"

    request = sent[0]
    assert request["messages"][1] == {"role": "user", "content": "What is recursion?"}
    assert request["format"]["properties"]["category"]["enum"] == list(categorizer.CATEGORIES)
    assert request["think"] is False


@pytest.mark.parametrize("content", ['{"category": "Cooking"}', "not json", '["Theory"]', "{}"])
def test_categorize_rejects_bad_answers(monkeypatch, content):
    fake_ollama(monkeypatch, content)
    assert categorizer.categorize("What is recursion?") is None


def test_categorize_returns_none_when_ollama_is_down(monkeypatch):
    fake_ollama(monkeypatch, error=ConnectionRefusedError())
    assert categorizer.categorize("What is recursion?") is None
