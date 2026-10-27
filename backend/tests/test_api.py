import pytest
from fastapi.testclient import TestClient

from app.database import store
from app.main import app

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
    client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote")
    vote_res = client.post(f"/sessions/{s_id}/questions/{q2['id']}/vote")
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
