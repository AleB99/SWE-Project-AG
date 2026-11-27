import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import store
from app.main import app, delete_orphans

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_database():
    store.clear()
    yield
    store.clear()


def beat(event_id, user_id):
    return client.put(f"/sessions/{event_id}/participants/{user_id}")


def count(event_id):
    return client.get(f"/sessions/{event_id}/participants").json()


def test_participant_count(fake_events):
    fake_events.ids |= {1, 2}
    assert count(1) == {"online": 0}

    for user in ["alice", "bob", "alice"]:
        assert beat(1, user).status_code == 204
    assert count(1) == {"online": 2}

    # Other events are counted separately
    beat(2, "carol")
    assert count(1) == {"online": 2}
    assert count(2) == {"online": 1}

    assert client.get("/sessions/999/participants").status_code == 404


def test_first_heartbeat_creates_the_user(fake_events):
    fake_events.ids |= {1, 2}
    assert client.get("/users/alice").status_code == 404

    beat(1, "alice")
    user = client.get("/users/alice").json()
    assert user["id"] == "alice"
    assert user["created_at"] == user["last_seen"]

    # The same browser in a second event is still one user
    beat(2, "alice")
    with sqlite3.connect(store.database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 2
    later = client.get("/users/alice").json()
    assert later["created_at"] == user["created_at"]
    assert later["last_seen"] >= user["last_seen"]


def test_heartbeat_for_unknown_event(fake_events):
    assert beat(42, "alice").status_code == 404
    fake_events.down = True
    assert beat(42, "alice").status_code == 503
    assert client.get("/users/alice").status_code == 404


def test_event_is_only_checked_on_the_first_heartbeat(fake_events):
    fake_events.ids.add(1)
    beat(1, "alice")
    asked = fake_events.asked
    beat(1, "alice")
    beat(1, "alice")
    assert fake_events.asked == asked


def test_participants_go_offline_when_their_page_stops_reporting(fake_events):
    fake_events.ids.add(1)
    beat(1, "alice")
    now = datetime.now(timezone.utc)
    assert store.count_online(1, now - timedelta(seconds=10)).online == 1
    # Seen from a moment where alice's last report is too old
    assert store.count_online(1, now + timedelta(seconds=1)).online == 0


def test_leaving_goes_offline_at_once(fake_events):
    fake_events.ids.add(1)
    beat(1, "alice")
    beat(1, "bob")

    assert client.post("/sessions/1/participants/alice/leave").status_code == 204
    assert count(1) == {"online": 1}
    assert client.get("/users/alice").status_code == 200  # the user itself stays

    beat(1, "alice")  # coming back counts as online again
    assert count(1) == {"online": 2}


def test_deleted_event_removes_its_participants(fake_events):
    fake_events.ids |= {1, 2}
    beat(1, "alice")
    beat(2, "alice")

    # What the event service calls after deleting event 1
    assert client.delete("/sessions/1/participants").status_code == 204
    assert store.session_ids() == [2]
    assert client.get("/users/alice").status_code == 200


def test_orphaned_participants_are_cleaned_up(fake_events):
    fake_events.ids |= {1, 2}
    beat(1, "alice")
    beat(2, "bob")
    fake_events.ids.discard(1)  # deleted, but the call never arrived

    fake_events.down = True
    assert delete_orphans() == 0
    fake_events.down = False
    assert delete_orphans() == 1
    assert store.session_ids() == [2]


def test_user_id_is_limited(fake_events):
    fake_events.ids.add(1)
    assert beat(1, "x" * 65).status_code == 422


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
