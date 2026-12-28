"""Exercise presenter account authorization across the real HTTP service boundary."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_service(path, port, environment):
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT / "backend" / path,
        env={**os.environ, **environment, "RABBITMQ_URL": ""},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def wait_ready(url, process):
    for _ in range(100):
        if process.poll() is not None:
            pytest.fail(f"Service exited before becoming ready: {url}")
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    pytest.fail(f"Service did not become ready: {url}")


def test_account_cookie_authorizes_question_moderation(tmp_path):
    event_port = free_port()
    question_port = free_port()
    event_url = f"http://127.0.0.1:{event_port}"
    question_url = f"http://127.0.0.1:{question_port}"
    services = []
    try:
        services.append(start_service("event-service", event_port, {
            "LIVEQA_DB_PATH": str(tmp_path / "events.db"),
        }))
        wait_ready(f"{event_url}/health", services[-1])
        services.append(start_service("question-service", question_port, {
            "LIVEQA_DB_PATH": str(tmp_path / "questions.db"),
            "EVENT_SERVICE_URL": event_url,
            "AI_SERVICE_URL": "http://127.0.0.1:1",
        }))
        wait_ready(f"{question_url}/health", services[-1])

        credentials = {"email": "presenter@example.org", "password": "university-password"}
        with httpx.Client(timeout=10) as owner, httpx.Client(timeout=10) as stranger:
            assert owner.post(f"{event_url}/account/register", json=credentials).status_code == 201
            event = owner.post(f"{event_url}/sessions", params={"title": "Lecture"}).json()
            event_id = event["id"]
            question = stranger.post(
                f"{question_url}/sessions/{event_id}/questions",
                json={"text": "How does recursion work?"},
            )
            assert question.status_code == 200
            question_url_path = f"{question_url}/sessions/{event_id}/questions/{question.json()['id']}"

            assert stranger.patch(f"{question_url_path}/visibility", params={"hidden": "true"}).status_code == 403
            assert owner.patch(f"{question_url_path}/visibility", params={"hidden": "true"}).status_code == 200
            assert stranger.get(f"{question_url}/sessions/{event_id}/questions").json() == []
            assert owner.patch(f"{question_url_path}/visibility", params={"hidden": "false"}).status_code == 200
            assert owner.post(f"{event_url}/account/logout").status_code == 204
            assert owner.patch(f"{question_url_path}/answered", params={"answered": "true"}).status_code == 403
            assert owner.post(f"{event_url}/account/login", json=credentials).status_code == 200
            assert owner.patch(f"{question_url_path}/answered", params={"answered": "true"}).status_code == 200
    finally:
        for process in reversed(services):
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
