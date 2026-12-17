from app import accounts
from app.database import EventStore
from app.main import app
from fastapi.testclient import TestClient


def test_registration_login_and_logout(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "store", EventStore(tmp_path / "accounts.db"))
    accounts.initialize()
    client = TestClient(app)
    credentials = {"email": "Teacher@example.org", "password": "long-password"}
    assert client.post("/account/register", json=credentials).status_code == 201
    assert client.get("/account").json() == {"email": "teacher@example.org"}
    assert client.post("/account/register", json=credentials).status_code == 409
    assert client.post("/account/logout").status_code == 204
    assert client.get("/account").status_code == 401
    wrong_password = {**credentials, "password": "wrong-password"}
    assert client.post("/account/login", json=wrong_password).status_code == 401
    assert client.post("/account/login", json=credentials).status_code == 200
    assert client.get("/account").status_code == 200


def test_account_owner_can_manage_from_another_browser(tmp_path, monkeypatch):
    from app import main

    isolated = EventStore(tmp_path / "owned.db")
    monkeypatch.setattr(accounts, "store", isolated)
    monkeypatch.setattr(main, "store", isolated)
    accounts.initialize()
    creator = TestClient(app)
    credentials = {"email": "owner@example.org", "password": "long-password"}
    assert creator.post("/account/register", json=credentials).status_code == 201
    event_id = creator.post("/sessions", params={"title": "Lecture"}).json()["id"]
    assert creator.post("/account/logout").status_code == 204
    assert creator.patch(f"/sessions/{event_id}/title", params={"title": "Denied"}).status_code == 403

    other_browser = TestClient(app)
    assert other_browser.patch(f"/sessions/{event_id}/title", params={"title": "Denied"}).status_code == 403
    assert other_browser.post("/account/login", json=credentials).status_code == 200
    assert other_browser.get("/account/events").json()[0]["id"] == event_id
    assert other_browser.patch(f"/sessions/{event_id}/title", params={"title": "Renamed"}).status_code == 200
    assert other_browser.get(f"/sessions/{event_id}/presenter-check").status_code == 204
    assert other_browser.post("/account/logout").status_code == 204
    assert other_browser.patch(f"/sessions/{event_id}/title", params={"title": "Denied"}).status_code == 403


def test_login_is_throttled_and_expires(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "store", EventStore(tmp_path / "throttle.db"))
    accounts.initialize()
    monkeypatch.setattr(accounts.time, "time", lambda: 10_000)
    client = TestClient(app)
    credentials = {"email": "owner@example.org", "password": "long-password"}
    assert client.post("/account/register", json=credentials).status_code == 201
    wrong_password = {**credentials, "password": "wrong-password"}
    for _ in range(5):
        assert client.post("/account/login", json=wrong_password).status_code == 401
    assert client.post("/account/login", json=credentials).status_code == 429
    monkeypatch.setattr(accounts.time, "time", lambda: 10_901)
    assert client.post("/account/login", json=credentials).status_code == 200
