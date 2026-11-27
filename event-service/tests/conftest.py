import atexit
import os
import shutil
import tempfile
from pathlib import Path

# Point the service at a throwaway database before it is imported
_tmp_dir = tempfile.mkdtemp(prefix="liveqa-event-tests-")
os.environ["LIVEQA_DB_PATH"] = str(Path(_tmp_dir) / "test.db")
atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def notified(monkeypatch):
    """Record "event deleted" notifications instead of calling the other services."""
    from app import notify

    deleted = []
    monkeypatch.setattr(notify, "event_deleted", deleted.append)
    return deleted
