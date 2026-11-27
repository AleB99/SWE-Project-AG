import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import ParticipantStore, store
from app.main import app, delete_orphans

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_database():
    store.clear()
    yield
    store.clear()


def beat(event_id, participant_id):
    return client.put(f"/sessions/{event_id}/participants/{participant_id}")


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


def test_same_browser_in_two_events(fake_events):
    fake_events.ids |= {1, 2}
    beat(1, "alice")
    beat(2, "alice")
    assert count(1) == {"online": 1}
    assert count(2) == {"online": 1}
    client.post("/sessions/1/participants/alice/leave")
    assert count(1) == {"online": 0}
    assert count(2) == {"online": 1}  # leaving one event doesn't leave the other


def test_old_database_with_users_table_is_upgraded(tmp_path):
    # The first version had a users table that participants pointed to
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE users (id TEXT PRIMARY KEY, created_at TEXT, last_seen TEXT);
            CREATE TABLE participants (
                session_id INTEGER, user_id TEXT REFERENCES users(id), last_seen TEXT,
                PRIMARY KEY (session_id, user_id)
            );
            INSERT INTO users VALUES ('alice', 'x', 'x');
            INSERT INTO participants VALUES (1, 'alice', 'x');
            """
        )
    upgraded = ParticipantStore(path)
    upgraded.touch(1, "bob")
    assert upgraded.session_ids() == [1]
    with sqlite3.connect(path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    assert "users" not in tables


def test_heartbeat_for_unknown_event(fake_events):
    assert beat(42, "alice").status_code == 404
    fake_events.down = True
    assert beat(42, "alice").status_code == 503
    assert store.session_ids() == []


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

    beat(1, "alice")  # coming back counts as online again
    assert count(1) == {"online": 2}


def test_deleted_event_removes_its_participants(fake_events):
    fake_events.ids |= {1, 2}
    beat(1, "alice")
    beat(2, "alice")

    # What the event service calls after deleting event 1
    assert client.delete("/sessions/1/participants").status_code == 204
    assert store.session_ids() == [2]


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


def test_participant_id_is_limited(fake_events):
    fake_events.ids.add(1)
    assert beat(1, "x" * 65).status_code == 422


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
