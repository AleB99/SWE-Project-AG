import atexit
import os
import shutil
import tempfile
from pathlib import Path

# Point the service at a throwaway database before it is imported
_tmp_dir = tempfile.mkdtemp(prefix="liveqa-user-tests-")
os.environ["LIVEQA_DB_PATH"] = str(Path(_tmp_dir) / "test.db")
atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fake_events(monkeypatch, request):
    """Replace the event service with a set of event IDs, so tests never call it.
    Tests add events to fake_events.ids, or set fake_events.down = True.
    fake_events.asked counts the lookups."""
    from app import events

    if request.module.__name__.endswith("test_events"):
        return None

    class FakeEvents:
        down = False

        def __init__(self):
            self.ids = set()
            self.asked = 0

        def get_event(self, event_id):
            self.asked += 1
            if self.down:
                raise events.EventServiceUnavailable("down")
            return {"id": event_id, "closed_at": None} if event_id in self.ids else None

    fake = FakeEvents()
    monkeypatch.setattr(events, "get_event", fake.get_event)
    return fake
