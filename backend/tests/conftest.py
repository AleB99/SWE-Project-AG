import atexit
import os
import shutil
import tempfile
from pathlib import Path

# Point the app at a throwaway database before it is imported,
# so running the tests never touches the real liveqa.db.
_tmp_dir = tempfile.mkdtemp(prefix="liveqa-tests-")
os.environ["LIVEQA_DB_PATH"] = str(Path(_tmp_dir) / "test.db")
atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch, request):
    """Replace the AI with a fake so tests never call Ollama.
    Tests set fake_ai.answer to choose the category (None = AI unavailable).
    test_categorizer.py tests the real function, so it is left alone there."""
    from app import categorizer

    if request.module.__name__.endswith("test_categorizer"):
        return None

    class FakeAI:
        answer = None
        asked = []

        def categorize(self, text, examples=None):
            self.asked.append(text)
            return self.answer

    fake = FakeAI()
    fake.asked = []
    monkeypatch.setattr(categorizer, "categorize", fake.categorize)
    return fake
