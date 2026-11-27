"""Tests for the event service client, with a fake HTTP layer."""
import io
import urllib.error

import pytest

from app import events


def fake_event_service(monkeypatch, body=None, error=None):
    sent = []

    def fake_urlopen(url, timeout):
        sent.append(url)
        if error:
            raise error
        return io.BytesIO(body.encode())

    monkeypatch.setattr(events.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_existing_event(monkeypatch):
    sent = fake_event_service(monkeypatch, '{"id": 3, "closed_at": null}')
    assert events.get_event(3) == {"id": 3, "closed_at": None}
    assert sent == [f"{events.EVENT_SERVICE_URL}/sessions/3"]


def test_missing_event(monkeypatch):
    fake_event_service(monkeypatch, error=urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO()))
    assert events.get_event(3) is None


@pytest.mark.parametrize("error", [
    urllib.error.HTTPError("u", 500, "Server Error", {}, io.BytesIO()),
    ConnectionRefusedError(),
])
def test_unreachable_event_service(monkeypatch, error):
    fake_event_service(monkeypatch, error=error)
    with pytest.raises(events.EventServiceUnavailable):
        events.get_event(3)


def test_bad_answer(monkeypatch):
    fake_event_service(monkeypatch, "not json")
    with pytest.raises(events.EventServiceUnavailable):
        events.get_event(3)
