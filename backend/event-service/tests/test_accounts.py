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
