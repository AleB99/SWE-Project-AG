import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import SQLiteStore, store
from app.main import app, categorize_missing, delete_expired_events

client = TestClient(app)


@pytest.fixture(autouse=True)
def run_around_tests():
    store.clear()
    yield
    store.clear()


def test_create_and_get_session():
    # Create session
    response = client.post("/sessions?title=Keynote")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["title"] == "Keynote"
    assert len(data["join_code"]) == 6

    # List sessions
    list_response = client.get("/sessions")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    # Get by ID
    get_response = client.get(f"/sessions/{data['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["title"] == "Keynote"


def test_join_session_by_code():
    create_res = client.post("/sessions?title=AllHands")
    session = create_res.json()
    code = session["join_code"]

    # Join with correct code
    join_res = client.get(f"/join/{code}")
    assert join_res.status_code == 200
    assert join_res.json()["id"] == session["id"]

    # Join with lowercase code (case-insensitive check)
    join_res_lower = client.get(f"/join/{code.lower()}")
    assert join_res_lower.status_code == 200

    # Join with nonexistent code
    bad_res = client.get("/join/INVALID")
    assert bad_res.status_code == 404
    assert bad_res.json()["detail"] == "Session not found"


def test_questions_flow():
    # Setup session
    session = client.post("/sessions?title=Q&A").json()
    s_id = session["id"]

    # Add question
    q1_res = client.post(f"/sessions/{s_id}/questions?text=When%20is%20the%20release?")
    assert q1_res.status_code == 200
    q1 = q1_res.json()
    assert q1["id"] == 1
    assert q1["votes"] == 0
    assert q1["answered"] is False

    # Add second question
    q2_res = client.post(f"/sessions/{s_id}/questions?text=Will%20there%20be%20lunch?")
    assert q2_res.status_code == 200
    q2 = q2_res.json()

    # Vote on q2 twice
    client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote?participant_id=p1")
    vote_res = client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote?participant_id=p2")
    assert vote_res.json()["votes"] == 2

    # Get questions - q2 should come first due to votes
    list_res = client.get(f"/sessions/{s_id}/questions")
    assert list_res.status_code == 200
    questions = list_res.json()
    assert len(questions) == 2
    assert questions[0]["id"] == q2["id"]
    assert questions[1]["id"] == q1["id"]

    # Mark question as answered
    patch_res = client.patch(f"/sessions/{s_id}/questions/{q1['id']}/answered?answered=true")
    assert patch_res.status_code == 200
    assert patch_res.json()["answered"] is True


def test_delete_session():
    session = client.post("/sessions?title=Temp").json()
    s_id = session["id"]
    client.post(f"/sessions/{s_id}/questions?text=Hello")

    # Delete removes the session and its questions
    assert client.delete(f"/sessions/{s_id}").status_code == 204
    assert client.get(f"/sessions/{s_id}").status_code == 404
    assert client.get(f"/join/{session['join_code']}").status_code == 404
    with store._connect() as connection:
        left = connection.execute(
            "SELECT COUNT(*) FROM questions WHERE session_id = ?", (s_id,)
        ).fetchone()[0]
    assert left == 0

    # Deleting again reports not found
    assert client.delete(f"/sessions/{s_id}").status_code == 404


def test_close_and_reopen_event():
    session = client.post("/sessions?title=Lecture").json()
    s_id = session["id"]
    question = client.post(f"/sessions/{s_id}/questions?text=First").json()
    assert session["closed_at"] is None
    assert session["deletes_at"] is None

    # Close: timestamps are set and participants can no longer ask or vote
    closed = client.patch(f"/sessions/{s_id}/closed?closed=true").json()
    assert closed["closed_at"] is not None
    assert closed["deletes_at"] is not None
    assert client.post(f"/sessions/{s_id}/questions?text=Late").status_code == 409
    vote_url = f"/sessions/{s_id}/questions/{question['id']}/vote?participant_id=p1"
    assert client.post(vote_url).status_code == 409

    # Questions stay readable while closed
    assert len(client.get(f"/sessions/{s_id}/questions").json()) == 1

    # Reopen: everything works again
    reopened = client.patch(f"/sessions/{s_id}/closed?closed=false").json()
    assert reopened["closed_at"] is None
    assert client.post(f"/sessions/{s_id}/questions?text=Again").status_code == 200

    assert client.patch("/sessions/999/closed?closed=true").status_code == 404


def test_closed_events_are_deleted_after_retention():
    expired = client.post("/sessions?title=Old").json()["id"]
    recent = client.post("/sessions?title=Recent").json()["id"]
    still_open = client.post("/sessions?title=Open").json()["id"]
    client.patch(f"/sessions/{expired}/closed?closed=true")
    client.patch(f"/sessions/{recent}/closed?closed=true")

    # Pretend the first event was closed 8 days ago
    eight_days_ago = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
    with store._connect() as connection:
        connection.execute(
            "UPDATE sessions SET closed_at = ? WHERE id = ?", (eight_days_ago, expired)
        )

    assert delete_expired_events() == 1
    assert client.get(f"/sessions/{expired}").status_code == 404
    assert client.get(f"/sessions/{recent}").status_code == 200
    assert client.get(f"/sessions/{still_open}").status_code == 200


def test_old_database_gets_closed_at_column(tmp_path):
    # A database from before events could be closed
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                join_code TEXT NOT NULL UNIQUE
            );
            INSERT INTO sessions (title, join_code) VALUES ('Legacy', 'ABC123');
            """
        )

    old_store = SQLiteStore(path)
    session = old_store.get_session_by_code("ABC123")
    assert session.title == "Legacy"
    assert session.closed_at is None


def test_participant_can_vote_only_once():
    s_id = client.post("/sessions?title=Votes").json()["id"]
    q_id = client.post(f"/sessions/{s_id}/questions?text=Hello").json()["id"]
    vote_url = f"/sessions/{s_id}/questions/{q_id}/vote"

    # First vote counts and is confirmed
    first = client.post(f"{vote_url}?participant_id=alice")
    assert first.status_code == 200
    assert first.json()["votes"] == 1
    assert first.json()["has_voted"] is True

    # Second vote from the same participant is refused and not counted
    again = client.post(f"{vote_url}?participant_id=alice")
    assert again.status_code == 409
    assert again.json()["detail"] == "You already voted for this question"

    # Someone else can still vote
    assert client.post(f"{vote_url}?participant_id=bob").json()["votes"] == 2

    # The question list tells each participant whether they voted
    alice_view = client.get(f"/sessions/{s_id}/questions?participant_id=alice").json()
    carol_view = client.get(f"/sessions/{s_id}/questions?participant_id=carol").json()
    assert alice_view[0]["has_voted"] is True
    assert carol_view[0]["has_voted"] is False
    assert alice_view[0]["votes"] == 2

    # A vote without a participant ID is rejected
    assert client.post(vote_url).status_code == 422


def test_new_question_gets_ai_category(fake_ai):
    fake_ai.answer = "Exam"
    s_id = client.post("/sessions?title=AI").json()["id"]

    # The response comes before the AI answers, so it has no category yet
    created = client.post(f"/sessions/{s_id}/questions?text=Is recursion on the exam?").json()
    assert created["category"] is None
    assert fake_ai.asked == ["Is recursion on the exam?"]

    # The background task saved it, so the next refresh shows it
    questions = client.get(f"/sessions/{s_id}/questions").json()
    assert questions[0]["category"] == "Exam"


def test_question_is_saved_when_ai_is_down(fake_ai):
    fake_ai.answer = None
    s_id = client.post("/sessions?title=AI").json()["id"]

    response = client.post(f"/sessions/{s_id}/questions?text=Hello?")
    assert response.status_code == 200
    questions = client.get(f"/sessions/{s_id}/questions").json()
    assert questions[0]["text"] == "Hello?"
    assert questions[0]["category"] is None


def test_missing_categories_are_filled_in_later(fake_ai):
    s_id = client.post("/sessions?title=AI").json()["id"]
    fake_ai.answer = None  # AI down while questions arrive
    client.post(f"/sessions/{s_id}/questions?text=First")
    client.post(f"/sessions/{s_id}/questions?text=Second")

    # Still down: nothing changes
    assert categorize_missing() == 0

    fake_ai.answer = "Theory"  # AI back
    assert categorize_missing() == 2
    assert {q["category"] for q in client.get(f"/sessions/{s_id}/questions").json()} == {"Theory"}
    assert categorize_missing() == 0


def test_ai_category_does_not_overwrite_existing_one():
    s_id = client.post("/sessions?title=AI").json()["id"]
    q_id = client.post(f"/sessions/{s_id}/questions?text=Hi").json()["id"]
    assert store.set_category(q_id, "Feedback") is True
    assert store.set_category(q_id, "Other") is False
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Feedback"


def test_old_database_gets_category_column(tmp_path):
    # A database from before AI categories
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                join_code TEXT NOT NULL UNIQUE,
                closed_at TEXT
            );
            CREATE TABLE questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                votes INTEGER NOT NULL DEFAULT 0,
                answered INTEGER NOT NULL DEFAULT 0
            );
            INSERT INTO sessions (title, join_code) VALUES ('Legacy', 'ABC123');
            INSERT INTO questions (session_id, text) VALUES (1, 'Old question');
            """
        )

    old_store = SQLiteStore(path)
    question = old_store.get_questions(1)[0]
    assert question.text == "Old question"
    assert question.category is None
    assert old_store.set_category(question.id, "Other") is True


def test_flagged_question_can_be_removed(fake_ai):
    fake_ai.answer = "Other"
    fake_ai.inappropriate = True
    s_id = client.post("/sessions?title=AI").json()["id"]
    bad = client.post(f"/sessions/{s_id}/questions?text=You are all idiots").json()
    fake_ai.inappropriate = False
    good = client.post(f"/sessions/{s_id}/questions?text=When is the exam?").json()
    client.post(f"/sessions/{s_id}/questions/{bad['id']}/vote?participant_id=alice")

    flags = {q["text"]: q["flagged"] for q in client.get(f"/sessions/{s_id}/questions").json()}
    assert flags == {"You are all idiots": True, "When is the exam?": False}

    assert client.delete(f"/sessions/{s_id}/questions/{bad['id']}").status_code == 204
    remaining = client.get(f"/sessions/{s_id}/questions").json()
    assert [q["id"] for q in remaining] == [good["id"]]
    # Its votes are gone too
    with sqlite3.connect(store.database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == 0

    # Removing it again, or from another event, finds nothing
    assert client.delete(f"/sessions/{s_id}/questions/{bad['id']}").status_code == 404
    other = client.post("/sessions?title=Other").json()["id"]
    assert client.delete(f"/sessions/{other}/questions/{good['id']}").status_code == 404
    assert client.delete(f"/sessions/999/questions/{good['id']}").status_code == 404


def test_closed_event_questions_can_still_be_removed():
    s_id = client.post("/sessions?title=Closed").json()["id"]
    q_id = client.post(f"/sessions/{s_id}/questions?text=Spam").json()["id"]
    client.patch(f"/sessions/{s_id}/closed?closed=true")
    assert client.delete(f"/sessions/{s_id}/questions/{q_id}").status_code == 204


def test_old_database_gets_flagged_column(tmp_path):
    # A database from before AI flags
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                join_code TEXT NOT NULL UNIQUE,
                closed_at TEXT
            );
            CREATE TABLE questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                votes INTEGER NOT NULL DEFAULT 0,
                answered INTEGER NOT NULL DEFAULT 0,
                category TEXT
            );
            INSERT INTO sessions (title, join_code) VALUES ('Legacy', 'ABC123');
            INSERT INTO questions (session_id, text, category) VALUES (1, 'Old question', 'Other');
            """
        )

    question = SQLiteStore(path).get_questions(1)[0]
    assert question.category == "Other"
    assert question.flagged is False


def test_participant_count():
    s_id = client.post("/sessions?title=Audience").json()["id"]
    count_url = f"/sessions/{s_id}/participants"
    assert client.get(count_url).json() == {"online": 0}

    # Participant pages refresh the question list with their ID
    for participant in ["alice", "bob", "alice"]:
        client.get(f"/sessions/{s_id}/questions?participant_id={participant}")
    # The presenter's page refreshes without an ID and is not counted
    client.get(f"/sessions/{s_id}/questions")
    assert client.get(count_url).json() == {"online": 2}

    # Other events are counted separately
    other = client.post("/sessions?title=Other").json()["id"]
    client.get(f"/sessions/{other}/questions?participant_id=carol")
    assert client.get(count_url).json() == {"online": 2}
    assert client.get(f"/sessions/{other}/participants").json() == {"online": 1}

    assert client.get("/sessions/999/participants").status_code == 404


def test_participants_go_offline_when_their_page_stops_refreshing():
    s_id = client.post("/sessions?title=Audience").json()["id"]
    client.get(f"/sessions/{s_id}/questions?participant_id=alice")

    now = datetime.now(timezone.utc)
    assert store.count_participants(s_id, now - timedelta(seconds=30)).online == 1
    # Seen from a moment where alice's last refresh is too old
    assert store.count_participants(s_id, now + timedelta(seconds=1)).online == 0


def test_participants_are_deleted_with_their_event():
    s_id = client.post("/sessions?title=Audience").json()["id"]
    client.get(f"/sessions/{s_id}/questions?participant_id=alice")
    client.delete(f"/sessions/{s_id}")
    with sqlite3.connect(store.database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 0


def test_participant_leaving_goes_offline_at_once():
    s_id = client.post("/sessions?title=Audience").json()["id"]
    for participant in ["alice", "bob"]:
        client.get(f"/sessions/{s_id}/questions?participant_id={participant}")

    assert client.post(f"/sessions/{s_id}/participants/alice/leave").status_code == 204
    assert client.get(f"/sessions/{s_id}/participants").json() == {"online": 1}

    # Coming back counts as online again
    client.get(f"/sessions/{s_id}/questions?participant_id=alice")
    assert client.get(f"/sessions/{s_id}/participants").json() == {"online": 2}

    assert client.post("/sessions/999/participants/alice/leave").status_code == 404


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
