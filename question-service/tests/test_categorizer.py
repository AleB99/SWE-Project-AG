"""Tests for the client that calls the categorizer service, with a fake HTTP layer."""
import io
import json
import urllib.error

import pytest

from app import categorizer


def fake_service(monkeypatch, body=None, error=None):
    """Make urlopen return `body` (or raise `error`). Returns the sent requests."""
    sent = []

    def fake_urlopen(request, timeout):
        sent.append(request)
        if error:
            raise error
        return io.BytesIO(body.encode())

    monkeypatch.setattr(categorizer.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_categorize_posts_json_and_returns_category(monkeypatch):
    sent = fake_service(monkeypatch, '{"category": "Theory", "inappropriate": true}')
    assert categorizer.categorize("What is recursion?") == {
        "category": "Theory", "inappropriate": True
    }

    assert sent[0].full_url == f"{categorizer.CATEGORIZER_URL}/categorize"
    assert sent[0].get_method() == "POST"
    assert sent[0].get_header("Content-type") == "application/json"
    assert json.loads(sent[0].data) == {"text": "What is recursion?"}


@pytest.mark.parametrize("body", [
    "not json", '["Theory"]', "{}",
    '{"category": "Theory"}',
    '{"category": 5, "inappropriate": false}',
    '{"category": "Theory", "inappropriate": "no"}',
])
def test_categorize_returns_none_on_bad_response(monkeypatch, body):
    fake_service(monkeypatch, body)
    assert categorizer.categorize("What is recursion?") is None


def test_categorize_returns_none_when_model_is_unavailable(monkeypatch):
    error = urllib.error.HTTPError("http://categorizer", 503, "Unavailable", {}, io.BytesIO())
    fake_service(monkeypatch, error=error)
    assert categorizer.categorize("What is recursion?") is None


def test_categorize_returns_none_when_service_is_down(monkeypatch):
    fake_service(monkeypatch, error=ConnectionRefusedError())
    assert categorizer.categorize("What is recursion?") is None
