import urllib.error
from datetime import UTC, datetime, timedelta

import pytest
from app import notify
from app.database import store
from app.main import app, delete_expired_events
from fastapi.testclient import TestClient

client = TestClient(app)


def key(session):
    """The header that proves we are the presenter of `session` (as returned on create)."""
    return {"X-Presenter-Key": session["presenter_key"]}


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
    k = key(session)
    assert session["closed_at"] is None
    assert session["deletes_at"] is None

    closed = client.patch(f"/sessions/{s_id}/closed?closed=true", headers=k).json()
    assert closed["closed_at"] is not None
    assert closed["deletes_at"] is not None

    # Closing again keeps the original time
    again = client.patch(f"/sessions/{s_id}/closed?closed=true", headers=k).json()
    assert again["closed_at"] == closed["closed_at"]

    reopened = client.patch(f"/sessions/{s_id}/closed?closed=false", headers=k).json()
    assert reopened["closed_at"] is None

    assert client.patch("/sessions/999/closed?closed=true").status_code == 404


def test_delete_session_notifies_the_question_service(notified):
    session = client.post("/sessions?title=Temp").json()
    k = key(session)
    s_id = session["id"]

    assert client.delete(f"/sessions/{s_id}", headers=k).status_code == 204
    assert client.get(f"/sessions/{s_id}").status_code == 404
    assert client.get(f"/join/{session['join_code']}").status_code == 404
    assert notified == [s_id]

    # Deleting again reports not found and notifies nobody
    assert client.delete(f"/sessions/{s_id}", headers=k).status_code == 404
    assert notified == [s_id]


def test_closed_events_are_deleted_after_retention(notified):
    old, new = client.post("/sessions?title=Old").json(), client.post("/sessions?title=Recent").json()
    expired, recent = old["id"], new["id"]
    still_open = client.post("/sessions?title=Open").json()["id"]
    client.patch(f"/sessions/{expired}/closed?closed=true", headers=key(old))
    client.patch(f"/sessions/{recent}/closed?closed=true", headers=key(new))

    # Pretend the first event was closed 8 days ago
    eight_days_ago = (datetime.now(UTC) - timedelta(days=8)).isoformat()
    with store._connect() as connection:
        connection.execute("UPDATE sessions SET closed_at = ? WHERE id = ?", (eight_days_ago, expired))

    assert delete_expired_events() == 1
    assert notified == [expired]
    assert client.get(f"/sessions/{expired}").status_code == 404
    assert client.get(f"/sessions/{recent}").status_code == 200
    assert client.get(f"/sessions/{still_open}").status_code == 200


def test_ids_are_never_reused():
    created = client.post("/sessions?title=A").json()
    first = created["id"]
    client.delete(f"/sessions/{first}", headers=key(created))
    assert client.post("/sessions?title=B").json()["id"] == first + 1


def test_notification_calls_the_question_service(monkeypatch):
    # The real notify function, with the network faked
    from importlib import reload

    real_notify = reload(notify)
    sent = []

    def fake_urlopen(request, timeout):
        sent.append((request.get_method(), request.full_url))
        raise urllib.error.URLError("question service down")  # must not raise

    monkeypatch.setattr(real_notify.urllib.request, "urlopen", fake_urlopen)
    real_notify.event_deleted(7)
    assert sent == [("DELETE", f"{real_notify.QUESTION_SERVICE_URL}/sessions/7/questions")]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_only_the_presenter_can_manage_the_event(notified):
    session = client.post("/sessions?title=Mine").json()
    s_id = session["id"]
    assert session["protected"] is True
    assert len(session["presenter_key"]) >= 30

    # The key is only given out once: reading or joining the event never shows it
    assert "presenter_key" not in client.get(f"/sessions/{s_id}").json()
    assert "presenter_key" not in client.get(f"/join/{session['join_code']}").json()
    assert all("presenter_key" not in s for s in client.get("/sessions").json())

    wrong = {"X-Presenter-Key": "guess"}
    for headers in ({}, wrong):
        assert client.patch(f"/sessions/{s_id}/closed?closed=true", headers=headers).status_code == 403
        assert client.delete(f"/sessions/{s_id}", headers=headers).status_code == 403
    assert client.get(f"/sessions/{s_id}").json()["closed_at"] is None
    assert notified == []

    # Another event's key doesn't work either
    other = client.post("/sessions?title=Other").json()
    assert client.delete(f"/sessions/{s_id}", headers=key(other)).status_code == 403


def test_presenter_check_for_other_services():
    session = client.post("/sessions?title=Mine").json()
    url = f"/sessions/{session['id']}/presenter-check"
    assert client.get(url, headers=key(session)).status_code == 204
    assert client.get(url, headers={"X-Presenter-Key": "guess"}).status_code == 403
    assert client.get(url).status_code == 403
    assert client.get("/sessions/999/presenter-check", headers=key(session)).status_code == 404


def test_only_the_key_hash_is_stored():
    session = client.post("/sessions?title=Mine").json()
    with store._connect() as connection:
        stored = connection.execute("SELECT presenter_key_hash FROM sessions").fetchone()[0]
    assert stored != session["presenter_key"]
    assert len(stored) == 64  # SHA-256


def test_events_from_before_keys_stay_manageable(tmp_path):
    # A database from before US16: no key column
    import sqlite3

    from app.database import EventStore

    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                                   join_code TEXT NOT NULL UNIQUE, closed_at TEXT);
            INSERT INTO sessions (title, join_code) VALUES ('Legacy', 'ABC123');
            """
        )
    old = EventStore(path)
    assert old.get_session(1).protected is False
    assert old.is_presenter(1, None) is True
    assert old.create_session("New").protected is True
