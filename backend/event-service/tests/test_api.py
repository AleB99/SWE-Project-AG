import urllib.error
from datetime import UTC, datetime, timedelta

import pytest
from app import notify
from app.database import store
from app.main import app, delete_expired_events
from fastapi.testclient import TestClient

client = TestClient(app)


def presenter_cookies(response):
    """Extract the presenter cookie from a session-creation response."""
    session_id = response.json()["id"]
    cookie_name = f"liveqa_presenter_{session_id}"
    return {cookie_name: response.cookies[cookie_name]}


@pytest.fixture(autouse=True)
def empty_database():
    client.cookies.clear()
    store.clear()
    yield
    client.cookies.clear()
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
    created = client.post("/sessions?title=Lecture")
    session = created.json()
    s_id = session["id"]
    cookies = presenter_cookies(created)
    assert session["closed_at"] is None
    assert session["deletes_at"] is None
    assert session["can_manage"] is True

    closed = client.patch(f"/sessions/{s_id}/closed?closed=true", cookies=cookies).json()
    assert closed["closed_at"] is not None
    assert closed["deletes_at"] is not None

    # Closing again keeps the original time
    again = client.patch(f"/sessions/{s_id}/closed?closed=true", cookies=cookies).json()
    assert again["closed_at"] == closed["closed_at"]

    reopened = client.patch(f"/sessions/{s_id}/closed?closed=false", cookies=cookies).json()
    assert reopened["closed_at"] is None

    assert client.patch("/sessions/999/closed?closed=true").status_code == 404


def test_delete_session_notifies_the_question_service(notified):
    created = client.post("/sessions?title=Temp")
    session = created.json()
    cookies = presenter_cookies(created)
    s_id = session["id"]

    deleted = client.delete(f"/sessions/{s_id}", cookies=cookies)
    assert deleted.status_code == 204
    assert f"liveqa_presenter_{s_id}" in deleted.headers.get("set-cookie", "")
    assert client.get(f"/sessions/{s_id}").status_code == 404
    assert client.get(f"/join/{session['join_code']}").status_code == 404
    assert notified == [s_id]

    # Deleting again reports not found and notifies nobody
    assert client.delete(f"/sessions/{s_id}", cookies=cookies).status_code == 404
    assert notified == [s_id]


def test_closed_events_are_deleted_after_retention(notified):
    c_old, c_new = client.post("/sessions?title=Old"), client.post("/sessions?title=Recent")
    old, new = c_old.json(), c_new.json()
    expired, recent = old["id"], new["id"]
    still_open = client.post("/sessions?title=Open").json()["id"]
    client.patch(f"/sessions/{expired}/closed?closed=true", cookies=presenter_cookies(c_old))
    client.patch(f"/sessions/{recent}/closed?closed=true", cookies=presenter_cookies(c_new))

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
    created = client.post("/sessions?title=A")
    first = created.json()["id"]
    client.delete(f"/sessions/{first}", cookies=presenter_cookies(created))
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
    created = client.post("/sessions?title=Mine")
    session = created.json()
    s_id = session["id"]
    cookie_name = f"liveqa_presenter_{s_id}"
    assert session["protected"] is True
    assert session["can_manage"] is True
    assert "presenter_key" not in session
    assert "httponly" in created.headers.get("set-cookie", "").lower()

    # Without the cookie, can_manage is False and presenter actions return 403
    anon = TestClient(app)
    assert anon.get(f"/sessions/{s_id}").json()["can_manage"] is False
    assert client.get(f"/sessions/{s_id}").json()["can_manage"] is True
    assert anon.get(f"/join/{session['join_code']}").json()["can_manage"] is False
    assert all(s["can_manage"] is False for s in anon.get("/sessions").json())

    wrong = {cookie_name: "0" * 64}
    for cookies in ({}, wrong):
        other_browser = TestClient(app, cookies=cookies)
        assert other_browser.patch(f"/sessions/{s_id}/closed?closed=true").status_code == 403
        assert other_browser.delete(f"/sessions/{s_id}").status_code == 403
    assert anon.get(f"/sessions/{s_id}").json()["closed_at"] is None
    assert notified == []

    # Another event's cookie doesn't work either
    other = TestClient(app)
    other.post("/sessions?title=Other")
    assert other.delete(f"/sessions/{s_id}").status_code == 403


def test_presenter_check_for_other_services():
    created = client.post("/sessions?title=Mine")
    s_id = created.json()["id"]
    url = f"/sessions/{s_id}/presenter-check"
    assert client.get(url).status_code == 204
    assert TestClient(app, cookies={f"liveqa_presenter_{s_id}": "0" * 64}).get(url).status_code == 403
    assert TestClient(app).get(url).status_code == 403
    assert client.get("/sessions/999/presenter-check").status_code == 404


def test_only_the_key_hash_is_stored():
    created = client.post("/sessions?title=Mine")
    token = presenter_cookies(created)[f"liveqa_presenter_{created.json()['id']}"]
    with store._connect() as connection:
        stored = connection.execute("SELECT presenter_key_hash FROM sessions").fetchone()[0]
    assert stored != token
    assert len(stored) == 64  # SHA-256


def test_events_from_before_keys_have_no_presenter(tmp_path):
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
    assert old.is_presenter(1, None) is False
    session, _ = old.create_session("New")
    assert session.protected is True


def test_rename_retains_event_identity_and_owner():
    event = client.post("/sessions?title=Original").json()
    url = f"/sessions/{event['id']}/title"
    assert TestClient(app).patch(url, params={"title": "Other"}).status_code == 403
    assert client.patch(url, params={"title": " "}).status_code == 400
    renamed = client.patch(url, params={"title": " Updated "}).json()
    assert renamed == {**event, "title": "Updated"}
    assert client.get(f"/join/{event['join_code']}").json() == renamed
