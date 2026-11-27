"""Tells the question and user services that an event was deleted, so they delete its data.

Best effort: if a service is unreachable, its own hourly cleanup removes the data later.
Set QUESTION_SERVICE_URL and USER_SERVICE_URL to use different servers.
"""
from __future__ import annotations

import os
import urllib.request

QUESTION_SERVICE_URL = os.environ.get("QUESTION_SERVICE_URL", "http://localhost:8002")
USER_SERVICE_URL = os.environ.get("USER_SERVICE_URL", "http://localhost:8003")
TIMEOUT_SECONDS = 5


def event_deleted(event_id: int) -> None:
    for url in (
        f"{QUESTION_SERVICE_URL}/sessions/{event_id}/questions",
        f"{USER_SERVICE_URL}/sessions/{event_id}/participants",
    ):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, method="DELETE"), timeout=TIMEOUT_SECONDS
            ):
                pass
        except OSError:  # HTTP errors are OSErrors too
            pass
