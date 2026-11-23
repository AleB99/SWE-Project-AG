"""HTTP client for the categorizer service (US13).

Set CATEGORIZER_URL to use a different server.
"""
from __future__ import annotations

import json
import os
import urllib.request

CATEGORIZER_URL = os.environ.get("CATEGORIZER_URL", "http://localhost:8001")
# Longer than the service's own 60s model timeout, so the service answers first
TIMEOUT_SECONDS = 65


def categorize(text: str) -> str | None:
    """Return the question's category, or None if the service is unavailable."""
    request = urllib.request.Request(
        f"{CATEGORIZER_URL}/categorize",
        data=json.dumps({"text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response).get("category")
    except (OSError, ValueError, AttributeError):  # HTTP errors are OSErrors too
        return None
