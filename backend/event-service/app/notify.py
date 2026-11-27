"""Tells the question service that an event was deleted, so it deletes its questions.

Best effort: if it is unreachable, its own hourly cleanup removes them later.
Set QUESTION_SERVICE_URL to use a different server.
"""
from __future__ import annotations

import os
import urllib.request

QUESTION_SERVICE_URL = os.environ.get("QUESTION_SERVICE_URL", "http://localhost:8002")
TIMEOUT_SECONDS = 5


def event_deleted(event_id: int) -> None:
    url = f"{QUESTION_SERVICE_URL}/sessions/{event_id}/questions"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, method="DELETE"), timeout=TIMEOUT_SECONDS
        ):
            pass
    except OSError:  # HTTP errors are OSErrors too
        pass
