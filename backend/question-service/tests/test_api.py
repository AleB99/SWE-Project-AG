import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.database import store
from app.main import app, categorize_missing, delete_orphans

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_database():
    store.clear()
    yield
    store.clear()


def ask(event_id, text):
    return client.post(f"/sessions/{event_id}/questions", params={"text": text})


def test_questions_flow(fake_events):
    s_id = fake_events.open(1)

    q1 = ask(s_id, "When is the release?").json()
    assert q1["id"] == 1
    assert q1["votes"] == 0
    assert q1["answered"] is False
    q2 = ask(s_id, "Will there be lunch?").json()

    # Two votes on q2 put it first
    client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote?participant_id=p1")
    assert client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote?participant_id=p2").json()["votes"] == 2
    questions = client.get(f"/sessions/{s_id}/questions").json()
    assert [q["id"] for q in questions] == [q2["id"], q1["id"]]

    answered = client.patch(f"/sessions/{s_id}/questions/{q1['id']}/answered?answered=true", headers=fake_events.presenter(s_id))
    assert answered.json()["answered"] is True


def test_empty_question_is_rejected(fake_events):
    assert ask(fake_events.open(1), "   ").status_code == 400


def test_unknown_event(fake_events):
    assert ask(42, "Hello?").status_code == 404
    assert client.get("/sessions/42/questions").status_code == 404
    assert client.post("/sessions/42/questions/1/vote?participant_id=p1").status_code == 404
    assert client.delete("/sessions/42/questions/1").status_code == 404


def test_event_service_down(fake_events):
    s_id = fake_events.open(1)
    ask(s_id, "Saved before")
    fake_events.down = True
    assert ask(s_id, "Hello?").status_code == 503
    assert client.get(f"/sessions/{s_id}/questions").status_code == 503
    fake_events.down = False
    assert len(client.get(f"/sessions/{s_id}/questions").json()) == 1


def test_closed_event(fake_events):
    s_id = fake_events.open(1)
    question = ask(s_id, "First").json()
    fake_events.closed(s_id)

    # No asking or voting, but reading, answering and removing still work
    assert ask(s_id, "Late").status_code == 409
    assert client.post(f"/sessions/{s_id}/questions/{question['id']}/vote?participant_id=p1").status_code == 409
    assert len(client.get(f"/sessions/{s_id}/questions").json()) == 1
    assert client.patch(f"/sessions/{s_id}/questions/{question['id']}/answered?answered=true", headers=fake_events.presenter(s_id)).status_code == 200
    assert client.delete(f"/sessions/{s_id}/questions/{question['id']}", headers=fake_events.presenter(s_id)).status_code == 204


def test_participant_can_vote_only_once(fake_events):
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hello").json()["id"]
    vote_url = f"/sessions/{s_id}/questions/{q_id}/vote"

    first = client.post(f"{vote_url}?participant_id=alice")
    assert first.json()["votes"] == 1
    assert first.json()["has_voted"] is True

    again = client.post(f"{vote_url}?participant_id=alice")
    assert again.status_code == 409
    assert again.json()["detail"] == "You already voted for this question"

    assert client.post(f"{vote_url}?participant_id=bob").json()["votes"] == 2

    # The question list tells each participant whether they voted
    alice_view = client.get(f"/sessions/{s_id}/questions?participant_id=alice").json()
    carol_view = client.get(f"/sessions/{s_id}/questions?participant_id=carol").json()
    assert alice_view[0]["has_voted"] is True
    assert carol_view[0]["has_voted"] is False

    assert client.post(vote_url).status_code == 422  # no participant ID


def test_question_belongs_to_its_event(fake_events):
    one, two = fake_events.open(1), fake_events.open(2)
    q_id = ask(one, "Hi").json()["id"]
    assert client.post(f"/sessions/{two}/questions/{q_id}/vote?participant_id=p1").status_code == 404
    assert client.patch(f"/sessions/{two}/questions/{q_id}/answered?answered=true", headers=fake_events.presenter(two)).status_code == 404
    assert client.delete(f"/sessions/{two}/questions/{q_id}", headers=fake_events.presenter(two)).status_code == 404
    assert client.get(f"/sessions/{two}/questions").json() == []


def test_new_question_gets_ai_category(fake_ai, fake_events):
    fake_ai.answer = "Exam"
    s_id = fake_events.open(1)

    # The response comes before the AI answers, so it has no category yet
    created = ask(s_id, "Is recursion on the exam?").json()
    assert created["category"] is None
    assert fake_ai.asked == ["Is recursion on the exam?"]

    # The background task saved it, so the next refresh shows it
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Exam"


def test_question_is_saved_when_ai_is_down(fake_ai, fake_events):
    fake_ai.answer = None
    s_id = fake_events.open(1)
    assert ask(s_id, "Hello?").status_code == 200
    question = client.get(f"/sessions/{s_id}/questions").json()[0]
    assert question["text"] == "Hello?"
    assert question["category"] is None


def test_missing_categories_are_filled_in_later(fake_ai, fake_events):
    s_id = fake_events.open(1)
    fake_ai.answer = None  # AI down while questions arrive
    ask(s_id, "First")
    ask(s_id, "Second")
    assert categorize_missing() == 0

    fake_ai.answer = "Theory"  # AI back
    assert categorize_missing() == 2
    assert {q["category"] for q in client.get(f"/sessions/{s_id}/questions").json()} == {"Theory"}
    assert categorize_missing() == 0


def test_ai_category_does_not_overwrite_existing_one(fake_events):
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hi").json()["id"]
    assert store.set_category(q_id, "Feedback") is True
    assert store.set_category(q_id, "Other") is False
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Feedback"


def test_flagged_question_can_be_removed(fake_ai, fake_events):
    fake_ai.answer = "Other"
    fake_ai.inappropriate = True
    s_id = fake_events.open(1)
    bad = ask(s_id, "You are all idiots").json()
    fake_ai.inappropriate = False
    good = ask(s_id, "When is the exam?").json()
    client.post(f"/sessions/{s_id}/questions/{bad['id']}/vote?participant_id=alice")

    flags = {q["text"]: q["flagged"] for q in client.get(f"/sessions/{s_id}/questions").json()}
    assert flags == {"You are all idiots": True, "When is the exam?": False}

    assert client.delete(f"/sessions/{s_id}/questions/{bad['id']}", headers=fake_events.presenter(s_id)).status_code == 204
    assert [q["id"] for q in client.get(f"/sessions/{s_id}/questions").json()] == [good["id"]]
    with sqlite3.connect(store.database_path) as connection:  # its votes are gone too
        assert connection.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == 0
    assert client.delete(f"/sessions/{s_id}/questions/{bad['id']}", headers=fake_events.presenter(s_id)).status_code == 404


def test_deleted_event_removes_all_its_questions(fake_events):
    one, two = fake_events.open(1), fake_events.open(2)
    q_id = ask(one, "Bye").json()["id"]
    client.post(f"/sessions/{one}/questions/{q_id}/vote?participant_id=alice")
    ask(two, "Stays")

    # What the event service calls after deleting event 1
    assert client.delete(f"/sessions/{one}/questions").status_code == 204
    with sqlite3.connect(store.database_path) as connection:
        assert connection.execute("SELECT session_id FROM questions").fetchall() == [(two,)]
        assert connection.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == 0


def test_orphaned_questions_are_cleaned_up(fake_events):
    one, two = fake_events.open(1), fake_events.open(2)
    ask(one, "Orphan")
    ask(two, "Stays")
    # Event 1 was deleted but the "event deleted" call never arrived
    del fake_events.events[one]

    fake_events.down = True  # event service unreachable: nothing is deleted
    assert delete_orphans() == 0
    fake_events.down = False
    assert delete_orphans() == 1
    assert store.session_ids() == [two]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_only_the_presenter_can_manage_questions(fake_events):
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hi").json()["id"]
    base = f"/sessions/{s_id}/questions/{q_id}"
    for headers in ({}, {"X-Presenter-Key": "guess"}, fake_events.presenter(2)):
        assert client.patch(f"{base}/answered?answered=true", headers=headers).status_code == 403
        assert client.patch(f"{base}/category?category=Exam", headers=headers).status_code == 403
        assert client.delete(base, headers=headers).status_code == 403
    question = client.get(f"/sessions/{s_id}/questions").json()[0]
    assert question["answered"] is False and question["category"] is None

    # Participants can still ask, vote and read without any key
    assert client.post(f"{base}/vote?participant_id=p1").status_code == 200

    fake_events.down = True  # can't check the key: refuse instead of guessing
    assert client.delete(base, headers=fake_events.presenter(s_id)).status_code == 503


def test_presenter_overrides_ai_category(fake_ai, fake_events):
    fake_ai.answer = "Theory"
    s_id = fake_events.open(1)
    q_id = ask(s_id, "How do I solve exercise 4?").json()["id"]
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Theory"

    url = f"/sessions/{s_id}/questions/{q_id}/category"
    changed = client.patch(f"{url}?category=Exercises", headers=fake_events.presenter(s_id))
    assert changed.status_code == 200
    assert changed.json()["category"] == "Exercises"
    assert changed.json()["category_by_presenter"] is True

    # The AI never changes it back
    assert store.set_category(q_id, "Other") is False
    assert categorize_missing() == 0
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Exercises"

    # Only the six categories are allowed
    assert client.patch(f"{url}?category=Cooking", headers=fake_events.presenter(s_id)).status_code == 422


def test_presenter_can_categorize_before_the_ai(fake_ai, fake_events):
    fake_ai.answer = None  # AI down
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hello?").json()["id"]
    client.patch(f"/sessions/{s_id}/questions/{q_id}/category?category=Other", headers=fake_events.presenter(s_id))
    fake_ai.answer = "Feedback"  # AI back: it must not overwrite the presenter
    assert categorize_missing() == 0
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Other"
