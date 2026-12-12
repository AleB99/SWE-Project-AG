"""HTTP client for the categorizer service (US13, US10).

Set CATEGORIZER_URL to use a different server.
"""
from __future__ import annotations

import json
import os
import urllib.request

CATEGORIZER_URL = os.environ.get("CATEGORIZER_URL", "http://localhost:8001")
# Longer than the service's own 60s model timeout, so the service answers first
TIMEOUT_SECONDS = 65


def categorize(text: str) -> dict | None:
    """Return {"category": ..., "inappropriate": True/False},
    or None if the service is unavailable or answers badly."""
    request = urllib.request.Request(
        f"{CATEGORIZER_URL}/categorize",
        data=json.dumps({"text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            answer = json.load(response)
    except (OSError, ValueError):  # HTTP errors are OSErrors too
        return None
    if not isinstance(answer, dict):
        return None
    category, inappropriate = answer.get("category"), answer.get("inappropriate")
    if not isinstance(category, str) or not isinstance(inappropriate, bool):
        return None
    return {"category": category, "inappropriate": inappropriate}


def group(questions: list[dict]) -> list[dict] | None:
    request = urllib.request.Request(
        f"{CATEGORIZER_URL}/groups",
        data=json.dumps({"questions": questions}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            result = json.load(response)["groups"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return result if isinstance(result, list) else None
