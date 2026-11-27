"""HTTP client for the event service: does an event exist, and is it open?

Set EVENT_SERVICE_URL to use a different server.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

EVENT_SERVICE_URL = os.environ.get("EVENT_SERVICE_URL", "http://localhost:8000")
TIMEOUT_SECONDS = 5


class EventServiceUnavailable(Exception):
    """The event service could not be reached or answered with an error."""


def get_event(event_id: int) -> dict | None:
    """The event as JSON, or None if it doesn't exist."""
    try:
        with urllib.request.urlopen(
            f"{EVENT_SERVICE_URL}/sessions/{event_id}", timeout=TIMEOUT_SECONDS
        ) as response:
            event = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise EventServiceUnavailable(str(error)) from error
    except (OSError, ValueError) as error:
        raise EventServiceUnavailable(str(error)) from error
    if not isinstance(event, dict):
        raise EventServiceUnavailable("unexpected answer")
    return event
