import io
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import notify
from app.database import store
from app.main import app, delete_expired_events

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_database():
    store.clear()
    yield
    store.clear()


def test_create_and_get_session():
    response = client.post("/sessions?title=Keynote")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["title"] == "Keynote"
    assert len(data["join_code"]) == 6
    assert "questions" not in data  # they live in the question service

    assert len(client.get("/sessions").json()) == 1
    assert client.get(f"/sessions/{data['id']}").json()["title"] == "Keynote"
    assert client.get("/sessions/999").status_code == 404


def test_empty_title_is_rejected():
    assert client.post("/sessions?title=%20%20").status_code == 400


def test_join_session_by_code():
    session = client.post("/sessions?title=AllHands").json()
    code = session["join_code"]

    assert client.get(f"/join/{code}").json()["id"] == session["id"]
    assert client.get(f"/join/{code.lower()}").status_code == 200  # not case-sensitive

    bad = client.get("/join/INVALID")
    assert bad.status_code == 404
    assert bad.json()["detail"] == "Session not found"


def test_close_and_reopen_event():
    session = client.post("/sessions?title=Lecture").json()
    s_id = session["id"]
    assert session["closed_at"] is None
    assert session["deletes_at"] is None

    closed = client.patch(f"/sessions/{s_id}/closed?closed=true").json()
    assert closed["closed_at"] is not None
    assert closed["deletes_at"] is not None

    # Closing again keeps the original time
    assert client.patch(f"/sessions/{s_id}/closed?closed=true").json()["closed_at"] == closed["closed_at"]

    reopened = client.patch(f"/sessions/{s_id}/closed?closed=false").json()
    assert reopened["closed_at"] is None

    assert client.patch("/sessions/999/closed?closed=true").status_code == 404


def test_delete_session_notifies_the_other_services(notified):
    session = client.post("/sessions?title=Temp").json()
    s_id = session["id"]

    assert client.delete(f"/sessions/{s_id}").status_code == 204
    assert client.get(f"/sessions/{s_id}").status_code == 404
    assert client.get(f"/join/{session['join_code']}").status_code == 404
    assert notified == [s_id]

    # Deleting again reports not found and notifies nobody
    assert client.delete(f"/sessions/{s_id}").status_code == 404
    assert notified == [s_id]


def test_closed_events_are_deleted_after_retention(notified):
    expired = client.post("/sessions?title=Old").json()["id"]
    recent = client.post("/sessions?title=Recent").json()["id"]
    still_open = client.post("/sessions?title=Open").json()["id"]
    client.patch(f"/sessions/{expired}/closed?closed=true")
    client.patch(f"/sessions/{recent}/closed?closed=true")

    # Pretend the first event was closed 8 days ago
    eight_days_ago = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
    with store._connect() as connection:
        connection.execute("UPDATE sessions SET closed_at = ? WHERE id = ?", (eight_days_ago, expired))

    assert delete_expired_events() == 1
    assert notified == [expired]
    assert client.get(f"/sessions/{expired}").status_code == 404
    assert client.get(f"/sessions/{recent}").status_code == 200
    assert client.get(f"/sessions/{still_open}").status_code == 200


def test_ids_are_never_reused():
    first = client.post("/sessions?title=A").json()["id"]
    client.delete(f"/sessions/{first}")
    assert client.post("/sessions?title=B").json()["id"] == first + 1


def test_notification_calls_both_services(monkeypatch):
    # The real notify function, with the network faked
    from importlib import reload

    real_notify = reload(notify)
    sent = []

    def fake_urlopen(request, timeout):
        sent.append((request.get_method(), request.full_url))
        if "participants" in request.full_url:
            raise urllib.error.URLError("user service down")  # must not stop anything
        return io.BytesIO(b"")

    monkeypatch.setattr(real_notify.urllib.request, "urlopen", fake_urlopen)
    real_notify.event_deleted(7)
    assert sent == [
        ("DELETE", f"{real_notify.QUESTION_SERVICE_URL}/sessions/7/questions"),
        ("DELETE", f"{real_notify.USER_SERVICE_URL}/sessions/7/participants"),
    ]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
