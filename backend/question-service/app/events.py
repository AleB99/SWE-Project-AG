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


def is_presenter(event_id: int, presenter_token: str | None, account_token: str | None = None) -> bool | None:
    """Whether the cookie belongs to the event's presenter (US16). None if the event doesn't exist."""
    headers = {"Cookie": f"liveqa_presenter_{event_id}={presenter_token}"} if presenter_token else {}
    if account_token:
        headers["Cookie"] = (headers.get("Cookie", "") + f"; liveqa_account={account_token}").lstrip("; ")
    request = urllib.request.Request(
        f"{EVENT_SERVICE_URL}/sessions/{event_id}/presenter-check", headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
            return True
    except urllib.error.HTTPError as error:
        if error.code == 403:
            return False
        if error.code == 404:
            return None
        raise EventServiceUnavailable(str(error)) from error
    except OSError as error:
        raise EventServiceUnavailable(str(error)) from error
