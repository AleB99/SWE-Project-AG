import atexit
import os
import shutil
import tempfile
from pathlib import Path

# Point the service at a throwaway database before it is imported,
# so running the tests never touches a real one.
_tmp_dir = tempfile.mkdtemp(prefix="liveqa-question-tests-")
os.environ["LIVEQA_DB_PATH"] = str(Path(_tmp_dir) / "test.db")
atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch, request):
    """Replace the AI with a fake so tests never call the categorizer.
    Tests set fake_ai.answer to choose the category (None = AI unavailable)
    and fake_ai.inappropriate to flag the question.
    test_categorizer.py tests the real client, so it is left alone there."""
    from app import categorizer

    if request.module.__name__.endswith("test_categorizer"):
        return None

    class FakeAI:
        answer = None
        inappropriate = False

        def __init__(self):
            self.asked = []

        def categorize(self, text):
            self.asked.append(text)
            if self.answer is None:
                return None
            return {"category": self.answer, "inappropriate": self.inappropriate}

    fake = FakeAI()
    monkeypatch.setattr(categorizer, "categorize", fake.categorize)
    return fake


@pytest.fixture(autouse=True)
def fake_events(monkeypatch, request):
    """Replace the event service with a dict of events, so tests never call it.
    Tests add events with fake_events.open(id) / .closed(id), or set .down = True.
    Each event's presenter key is "key-<id>"; fake_events.presenter(id) is that header."""
    from app import events

    if request.module.__name__.endswith("test_events"):
        return None

    class FakeEvents:
        down = False

        def __init__(self):
            self.events = {}

        def open(self, event_id):
            self.events[event_id] = {"id": event_id, "closed_at": None}
            return event_id

        @staticmethod
        def presenter(event_id):
            return {f"liveqa_presenter_{event_id}": f"{event_id:064x}"}

        def is_presenter(self, event_id, presenter_token):
            if self.down:
                raise events.EventServiceUnavailable("down")
            if event_id not in self.events:
                return None
            return presenter_token == f"{event_id:064x}"

        def closed(self, event_id):
            self.events[event_id] = {"id": event_id, "closed_at": "2026-01-01T00:00:00+00:00"}
            return event_id

        def get_event(self, event_id):
            if self.down:
                raise events.EventServiceUnavailable("down")
            return self.events.get(event_id)

    fake = FakeEvents()
    monkeypatch.setattr(events, "get_event", fake.get_event)
    monkeypatch.setattr(events, "is_presenter", fake.is_presenter)
    return fake
