import sqlite3

import pytest
from app import messaging, submissions
from app.database import store
from app.main import app, categorize_missing, delete_orphans
from fastapi.testclient import TestClient

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_database():
    client.cookies.clear()
    store.clear()
    yield
    client.cookies.clear()
    store.clear()


def participant_cookies(seed: str = "1") -> dict[str, str]:
    return {"liveqa_participant": (seed * 64)[:64]}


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
    client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote", cookies=participant_cookies("a"))
    assert client.post(
        f"/sessions/{s_id}/questions/{q2['id']}/vote", cookies=participant_cookies("b")
    ).json()["votes"] == 2
    questions = client.get(f"/sessions/{s_id}/questions").json()
    assert [q["id"] for q in questions] == [q2["id"], q1["id"]]

    answered = client.patch(
        f"/sessions/{s_id}/questions/{q1['id']}/answered?answered=true",
        cookies=fake_events.presenter(s_id),
    )
    assert answered.json()["answered"] is True


def test_empty_question_is_rejected(fake_events):
    assert ask(fake_events.open(1), "   ").status_code == 400


def test_unknown_event(fake_events):
    assert ask(42, "Hello?").status_code == 404
    assert client.get("/sessions/42/questions").status_code == 404
    assert client.post("/sessions/42/questions/1/vote", cookies=participant_cookies("a")).status_code == 404
    assert client.delete("/sessions/42/questions/1").status_code == 404


def test_event_service_down(fake_events):
    s_id = fake_events.open(1)
    ask(s_id, "Saved before")
    fake_events.down = True
    assert ask(s_id, "Hello?").status_code == 503
    assert client.get(f"/sessions/{s_id}/questions").status_code == 503
    fake_events.down = False
    assert len(client.get(f"/sessions/{s_id}/questions").json()) == 1


@pytest.mark.parametrize("reason", [None, "event_closed", "event_missing"])
def test_pending_submission_survives_failed_publish_and_resolves_once(monkeypatch, fake_events, reason):
    session_id = fake_events.open(1)
    fake_events.down = True
    monkeypatch.setattr(messaging, "URL", "amqp://test")
    monkeypatch.setattr(messaging, "publish", lambda *_: False)

    response = ask(session_id, "Submitted during outage")
    assert response.status_code == 202
    status_url = f"/sessions/{session_id}/questions/submissions/{response.json()['receipt']}"
    assert client.get(status_url).json()["status"] == "pending"
    assert client.get(status_url.replace("/sessions/1/", "/sessions/2/")).status_code == 404
    assert store.get_questions(session_id) == []
    [submission_id] = store.unpublished_submissions()

    published = []
    monkeypatch.setattr(messaging, "publish", lambda *args: published.append(args) or True)
    submissions.publish_outbox()
    assert published == [(messaging.SUBMISSIONS, submission_id)]
    assert store.unpublished_submissions() == []
    assert submissions.verify(submission_id) is False

    fake_events.down = False
    if reason == "event_closed":
        fake_events.closed(session_id)
    elif reason == "event_missing":
        del fake_events.events[session_id]
    assert submissions.verify(submission_id) is True
    assert submissions.verify(submission_id) is True

    status = client.get(status_url).json()
    assert status["reason"] == reason
    if reason is None:
        [question] = store.get_questions(session_id)
        assert status == {"status": "accepted", "reason": None, "question_id": question.id}
        assert question.text == "Submitted during outage"
        assert published[1:] == [(messaging.CATEGORIZE, session_id, question.id)]
    else:
        assert status["status"] == "rejected"
        assert store.get_questions(session_id) == []


def test_closed_event(fake_events):
    s_id = fake_events.open(1)
    question = ask(s_id, "First").json()
    fake_events.closed(s_id)

    # No asking or voting, but reading, answering and removing still work
    assert ask(s_id, "Late").status_code == 409
    url = f"/sessions/{s_id}/questions/{question['id']}"
    presenter = fake_events.presenter(s_id)
    assert client.post(f"{url}/vote", cookies=participant_cookies("a")).status_code == 409
    assert len(client.get(f"/sessions/{s_id}/questions").json()) == 1
    assert client.patch(f"{url}/answered?answered=true", cookies=presenter).status_code == 200
    assert client.delete(url, cookies=presenter).status_code == 204


def test_participant_can_vote_only_once(fake_events):
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hello").json()["id"]
    vote_url = f"/sessions/{s_id}/questions/{q_id}/vote"

    # Loading questions sets an HttpOnly participant cookie when none is present
    alice = TestClient(app)
    listed = alice.get(f"/sessions/{s_id}/questions")
    assert "httponly" in listed.headers.get("set-cookie", "").lower()

    first = alice.post(vote_url)
    assert first.json()["votes"] == 1
    assert first.json()["has_voted"] is True

    again = alice.post(vote_url)
    assert again.status_code == 409
    assert again.json()["detail"] == "You already voted for this question"

    bob = TestClient(app, cookies=participant_cookies("b"))
    assert bob.post(vote_url).json()["votes"] == 2

    # The question list tells each participant whether they voted
    alice_view = alice.get(f"/sessions/{s_id}/questions").json()
    carol_view = TestClient(app, cookies=participant_cookies("c")).get(
        f"/sessions/{s_id}/questions"
    ).json()
    assert alice_view[0]["has_voted"] is True
    assert carol_view[0]["has_voted"] is False

    assert TestClient(app).post(vote_url).status_code == 400  # no participant cookie


def test_question_belongs_to_its_event(fake_events):
    one, two = fake_events.open(1), fake_events.open(2)
    q_id = ask(one, "Hi").json()["id"]
    vote_resp = client.post(
        f"/sessions/{two}/questions/{q_id}/vote", cookies=participant_cookies("a")
    )
    assert vote_resp.status_code == 404
    url, presenter = f"/sessions/{two}/questions/{q_id}", fake_events.presenter(two)
    assert client.patch(f"{url}/answered?answered=true", cookies=presenter).status_code == 404
    assert client.delete(url, cookies=presenter).status_code == 404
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
    client.post(f"/sessions/{s_id}/questions/{bad['id']}/vote", cookies=participant_cookies("a"))

    assert all("flagged" not in q for q in client.get(f"/sessions/{s_id}/questions").json())
    review = client.get(f"/sessions/{s_id}/questions?presenter=true", cookies=fake_events.presenter(s_id))
    flags = {q["text"]: q["flagged"] for q in review.json()}
    assert flags == {"You are all idiots": True, "When is the exam?": False}

    bad_url, presenter = f"/sessions/{s_id}/questions/{bad['id']}", fake_events.presenter(s_id)
    assert client.delete(bad_url, cookies=presenter).status_code == 204
    assert [q["id"] for q in client.get(f"/sessions/{s_id}/questions").json()] == [good["id"]]
    with sqlite3.connect(store.database_path) as connection:  # its votes are gone too
        assert connection.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == 0
    assert client.delete(bad_url, cookies=presenter).status_code == 404


def test_deleted_event_removes_all_its_questions(fake_events):
    one, two = fake_events.open(1), fake_events.open(2)
    q_id = ask(one, "Bye").json()["id"]
    client.post(f"/sessions/{one}/questions/{q_id}/vote", cookies=participant_cookies("a"))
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
    for cookies in ({}, {f"liveqa_presenter_{s_id}": "0" * 64}, fake_events.presenter(2)):
        assert client.patch(f"{base}/answered?answered=true", cookies=cookies).status_code == 403
        assert client.patch(f"{base}/category?category=Exam", cookies=cookies).status_code == 403
        assert client.delete(base, cookies=cookies).status_code == 403
    question = client.get(f"/sessions/{s_id}/questions").json()[0]
    assert question["answered"] is False and question["category"] is None

    # Participants can still ask, vote and read without any presenter cookie
    assert client.post(f"{base}/vote", cookies=participant_cookies("a")).status_code == 200

    fake_events.down = True  # can't check the cookie: refuse instead of guessing
    assert client.delete(base, cookies=fake_events.presenter(s_id)).status_code == 503


def test_presenter_overrides_ai_category(fake_ai, fake_events):
    fake_ai.answer = "Theory"
    s_id = fake_events.open(1)
    q_id = ask(s_id, "How do I solve exercise 4?").json()["id"]
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Theory"

    url = f"/sessions/{s_id}/questions/{q_id}/category"
    changed = client.patch(f"{url}?category=Exercises", cookies=fake_events.presenter(s_id))
    assert changed.status_code == 200
    assert changed.json()["category"] == "Exercises"
    assert changed.json()["category_by_presenter"] is True

    # The AI never changes it back
    assert store.set_category(q_id, "Other") is False
    assert categorize_missing() == 0
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Exercises"

    # Only the six categories are allowed
    assert client.patch(f"{url}?category=Cooking", cookies=fake_events.presenter(s_id)).status_code == 422


def test_presenter_can_categorize_before_the_ai(fake_ai, fake_events):
    fake_ai.answer = None  # AI down
    s_id = fake_events.open(1)
    q_id = ask(s_id, "Hello?").json()["id"]
    url = f"/sessions/{s_id}/questions/{q_id}/category?category=Other"
    client.patch(url, cookies=fake_events.presenter(s_id))
    fake_ai.answer = "Feedback"  # AI back: it must not overwrite the presenter
    assert categorize_missing() == 0
    assert client.get(f"/sessions/{s_id}/questions").json()[0]["category"] == "Other"


def test_moderation_and_withdrawal(fake_events):
    event = fake_events.open(1)
    base = f"/sessions/{event}/questions"
    presenter = TestClient(app, cookies=fake_events.presenter(event))
    alice, bob = TestClient(app), TestClient(app)
    qid = alice.post(base, json={"text": "first\nsecond"}).json()["id"]
    url = f"{base}/{qid}"
    assert alice.post(base, json={"text": "x" * 2001}).status_code == 400
    assert alice.get(base + "?presenter=true").status_code == 403
    assert alice.patch(url + "/visibility?hidden=true").status_code == 403
    for person in (alice, bob):
        person.get(base)
        assert "flagged" not in person.post(url + "/vote").json()
    presenter.patch(url + "/answered?answered=true")
    assert presenter.patch(url + "/visibility?hidden=true").json()["hidden"]
    assert alice.get(base).json() == []
    assert alice.delete(url + "/vote").status_code == 404
    assert bob.post(url + "/vote").status_code == 404
    assert presenter.get(base + "?presenter=true").json()[0]["votes"] == 2
    presenter.patch(url + "/visibility?hidden=false")
    assert alice.get(base).json()[0]["answered"]
    for _ in range(2):
        result = alice.delete(url + "/vote").json()
        assert result["votes"] == 1 and not result["has_voted"]
    assert bob.get(base).json()[0]["has_voted"]
    fake_events.closed(event)
    assert bob.delete(url + "/vote").status_code == 409


def test_cleanup_after_event_lookup_fences_late_submission(fake_events, monkeypatch):
    event = fake_events.open(1)

    def cleanup_before_insert(session_id):
        store.delete_for_session(session_id)
        return {"id": session_id, "closed_at": None}

    monkeypatch.setattr("app.main.events.get_event", cleanup_before_insert)
    assert ask(event, "late").status_code == 409
    assert store.get_questions(event) == []


def test_grouping_uses_only_visible_event_questions(fake_events, monkeypatch):
    event, other = fake_events.open(1), fake_events.open(2)
    base = f"/sessions/{event}/questions"
    presenter = TestClient(app, cookies=fake_events.presenter(event))
    one = ask(event, "one").json()["id"]
    ask(other, "another event")
    assert client.post(base + "/groups").status_code == 403
    assert presenter.post(base + "/groups").json() == {"groups": []}
    two = ask(event, "two").json()["id"]
    hidden = ask(event, "hidden").json()["id"]
    store.set_hidden(event, hidden, True)

    def group(questions):
        assert {q["id"] for q in questions} == {one, two}
        return [{"title": "Related", "question_ids": [one, two]}]

    monkeypatch.setattr("app.main.ai_client.group", group)
    assert presenter.post(base + "/groups").json()["groups"][0]["question_ids"] == [one, two]

    def hide_during_grouping(questions):
        result = group(questions)
        store.set_hidden(event, one, True)
        return result

    monkeypatch.setattr("app.main.ai_client.group", hide_during_grouping)
    assert presenter.post(base + "/groups").json() == {"groups": []}
    store.set_hidden(event, one, False)
    monkeypatch.setattr("app.main.ai_client.group", lambda questions: None)
    assert presenter.post(base + "/groups").status_code == 503


def test_existing_database_migrates_with_votes_and_moderation_intact(tmp_path):
    from app.database import QuestionStore

    path = tmp_path / "existing.db"
    previous = QuestionStore(path)
    qid = previous.add_question(7, "Existing question").id
    previous.change_vote(7, qid, "alice", False)
    previous.mark_question_answered(qid, True)
    previous.set_category_by_presenter(qid, "Exam")
    with sqlite3.connect(path) as connection:
        connection.execute("ALTER TABLE questions DROP COLUMN hidden")
        connection.execute("DROP TABLE deleted_sessions")

    upgraded = QuestionStore(path)
    question, = upgraded.get_questions(7, "alice")
    assert question.id == qid and not question.hidden
    assert question.has_voted and question.votes == 1
    assert question.answered and question.category_by_presenter and question.category == "Exam"
    assert upgraded.delete_for_session(7) == 1
    assert QuestionStore(path).add_question(7, "Late") is None


def test_similar_draft_only_matches_open_visible_questions_in_event(fake_events, monkeypatch):
    event, other = fake_events.open(1), fake_events.open(2)
    visible = ask(event, "What is recursion?").json()["id"]
    hidden = ask(event, "hidden").json()["id"]
    answered = ask(event, "answered").json()["id"]
    ask(other, "another event")
    store.set_hidden(event, hidden, True)
    store.mark_question_answered(answered, True)

    def match(draft, questions):
        assert questions == [{"id": visible, "text": "What is recursion?"}]
        return visible

    monkeypatch.setattr("app.main.ai_client.similar", match)
    result = client.post(f"/sessions/{event}/questions/similar", json={"text": "Explain recursion?"})
    assert result.json() == {"question_id": visible}
